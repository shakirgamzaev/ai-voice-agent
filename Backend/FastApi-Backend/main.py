from asyncio import timeout
from collections.abc import AsyncGenerator
from contextlib import aclosing, asynccontextmanager
import logging
from os import getenv
from typing import Annotated
from uuid import UUID
import json
from jwt import PyJWKSet
from fastapi import BackgroundTasks, Cookie, Depends, FastAPI, Header, HTTPException, Query, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.sse import EventSourceResponse, ServerSentEvent
from fastapi.websockets import WebSocket, WebSocketDisconnect
from psycopg.errors import ForeignKeyViolation, UniqueViolation
from redis.asyncio import Redis, RedisCluster
from redis.exceptions import RedisClusterException, RedisError

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlmodel import Session, col, create_engine, select
from sqlmodel.ext.asyncio.session import AsyncSession
from models.ApplicationModels.dashboard_thread import DashboardThread
from models.ApplicationModels.event_models.thread_created_event import ThreadCreatedEvent
from models.ApplicationModels.event_models.message_created_event import MessageCreatedEvent
from models.ApplicationModels.MessagesIn import (
    CustomerUserIn,
    CustomerUserResponse,
    HistoryMessage,
    MessageAccepted,
    MessageIn,
)
from models.db.customer_session import CustomerSession
from models.db.customer_user import CustomerUser
from models.db.thread import Thread
from models.db.message import Message
from utils.customer_session import (
    CUSTOMER_SESSION_COOKIE,
    require_customer_id,
    require_thread_session,
    set_customer_session_cookie,
)
from utils.database import get_session
from utils.publish_event import publish_dashboard_event
from routes.agent.agent_routes import agent_route
from routes.dashboard.dashboard_routes import dashboard_router
from routes.dashboard.dashbaord_websocket import websocket_router
from utils.message_response_stream import RedisEntryId, authenticate_message_response_stream_access
import boto3
from os import environ
from urllib.request import Request as URLRequest, urlopen



logger = logging.getLogger(__name__)
sqs = boto3.client("sqs")


async def check_database_connection(engine: AsyncEngine) -> None:
    async with AsyncSession(engine) as session:
        await session.exec(select(1))


#function that calls better auth which lives in dashboard sveltekit server and fetches the jwks public key that is used to verify the incoming jwt tokens
def fetch_dashboard_jwks() -> PyJWKSet:
    request = URLRequest(environ["DASHBOARD_JWKS_URL"])
    if host := getenv("DASHBOARD_JWKS_HOST"):
        request.add_header("Host", host)

    with urlopen(request, timeout=5) as response:
        jwks = json.load(response)

    if not isinstance(jwks, dict) or not isinstance(jwks.get("keys"), list) or not jwks["keys"]:
        raise ValueError("Dashboard JWKS must contain a non-empty keys array")
    return PyJWKSet.from_dict(jwks)



@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    database_url = getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("Set DATABASE_URL before starting FastAPI.")
    redis_url = getenv("REDIS_URL")
    if not redis_url:
        raise RuntimeError("Set REDIS_URL before starting FastAPI.")

    connect_args = {"connect_timeout": 8}
    engine = create_async_engine(database_url, pool_pre_ping=True, connect_args=connect_args)
    # Keep the existing HTTP routes working until get_session uses AsyncSession.
    sync_engine = create_engine(database_url, pool_pre_ping=True, connect_args=connect_args)
    try:
        await check_database_connection(engine)
        if getenv("REDIS_CLUSTER_MODE", "").lower() == "true":
            client = RedisCluster.from_url(redis_url, ssl=True, decode_responses=True)
        else:
            client = Redis.from_url(redis_url, decode_responses=True)
        async with aclosing(client) as redis_client:
            async with timeout(5):
                await redis_client.ping()
            app.state.engine = engine
            app.state.sync_engine = sync_engine
            app.state.redis = redis_client
            app.state.jwk = await run_in_threadpool(fetch_dashboard_jwks)
            yield
    finally:
        await engine.dispose()
        await run_in_threadpool(sync_engine.dispose)


app = FastAPI(lifespan=lifespan)
if dashboard_origin := getenv("DASHBOARD_JWT_ISSUER"):
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[dashboard_origin],
        allow_methods=["POST"],
        allow_headers=["Authorization"],
    )
app.include_router(dashboard_router)
app.include_router(websocket_router)
# Enable only where the internal routes are isolated from public traffic.
if getenv("ENABLE_AGENT_ROUTES") == "true":
    app.include_router(agent_route)


@app.exception_handler(WebSocketDisconnect)
async def handle_websocket_disconnect(websocket: WebSocket, exc: WebSocketDisconnect) -> None:
    # A client can disconnect during authentication, before the endpoint starts.
    return None


# Deliberately checks nothing but the process itself: if this also checked Postgres or Redis,
# one dependency outage would make the load balancer take every instance out of service.
@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/customer-session")
def get_customer_session(
    organization_id: Annotated[str, Query(min_length=1)],
    response: Response,
    session: Annotated[Session, Depends(get_session)],
    session_cookie: Annotated[str | None, Cookie(alias=CUSTOMER_SESSION_COOKIE)] = None,
) -> CustomerUserResponse:
    headers = {"Cache-Control": "no-store"}
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Valid customer session required", headers=headers
    )
    if not session_cookie:
        raise unauthorized

    statement = (
        select(CustomerUser, Thread.id)
        .join(CustomerSession, col(CustomerSession.customer_user_id) == col(CustomerUser.id))
        .outerjoin(Thread, col(Thread.customer_user_id) == col(CustomerUser.id))
        .where(
            col(CustomerSession.id) == CustomerSession.hash_token(session_cookie),
            col(CustomerSession.expires_at) > func.clock_timestamp(),
            col(CustomerUser.organization_id) == organization_id,
        )
        .order_by(col(Thread.created_at).desc(), col(Thread.id).desc())
        .limit(1)
    )
    result = session.exec(statement).one_or_none()
    if result is None:
        raise unauthorized

    customer, thread_id = result
    if thread_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Thread not found", headers=headers)

    response.headers.update(headers)
    return CustomerUserResponse(
        id=customer.id,
        organization_id=customer.organization_id,
        name=customer.name,
        email=customer.email,
        thread_id=thread_id,
    )


@app.get("/threads/{thread_id}/messages")
def get_message_history(
    thread_id: UUID,
    response: Response,
    customer_id: Annotated[UUID, Depends(require_customer_id)],
    session: Annotated[Session, Depends(get_session, scope="function")],
) -> list[HistoryMessage]:
    # An owned thread with no messages produces one row containing None.
    rows = session.exec(
        select(Message)
        .select_from(Thread)
        .outerjoin(Message, col(Message.thread_id) == col(Thread.id))
        .where(col(Thread.id) == thread_id, col(Thread.customer_user_id) == customer_id)
        .order_by(col(Message.created_at), col(Message.id))
    ).all()
    if not rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Thread not found")
    response.headers["Cache-Control"] = "private, no-store"
    return [HistoryMessage.model_validate(row, from_attributes=True) for row in rows if row is not None]


@app.post(
    "/threads/{thread_id}/messages",
    status_code=status.HTTP_202_ACCEPTED,
)
async def post_message(
    thread_id: UUID,
    message: MessageIn,
    request: Request,
    organization_id: Annotated[str, Depends(require_thread_session, scope="function")],
    session: Annotated[Session, Depends(get_session)],
) -> MessageAccepted:
    #save the user posted message in the messages table
    user_message = Message(
        id=message.message_id,
        thread_id=thread_id,
        role="user",
        text=message.text
    )
    session.add(user_message)
    try:
        # Capture PostgreSQL's timestamp before commit expires the ORM object.
        await run_in_threadpool(session.flush)
        if user_message.created_at is None:
            raise RuntimeError("Missing creation time for new message")
        message_created_event = MessageCreatedEvent(
            thread_id=thread_id,
            created_at=user_message.created_at,
            message=HistoryMessage.model_validate(user_message, from_attributes=True),
        )
        await run_in_threadpool(session.commit)
    except IntegrityError as error:
        if isinstance(error.orig, UniqueViolation):
            raise HTTPException(status.HTTP_409_CONFLICT, "Message ID already exists") from error
        if isinstance(error.orig, ForeignKeyViolation):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Thread not found") from error
        raise
    except OperationalError as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Could not confirm the message was saved"
        ) from error

    # A failed live notification should not prevent the agent job from reaching SQS.
    redis: Redis | RedisCluster = request.app.state.redis
    try:
        async with timeout(2):
            await publish_dashboard_event(redis, organization_id, message_created_event)
    except (RedisError, RedisClusterException, TimeoutError):
        logger.exception("Could not publish message.created for message %s", message.message_id)

    #add the message into the SQS queue and send the 202 accepted message with message_id 
    await run_in_threadpool(
        sqs.send_message,
        QueueUrl=getenv("SQS_QUEUE_ID"),
        MessageBody=json.dumps({
            "thread_id": str(thread_id),
            "message_id": str(message.message_id),
            "text": message.text
        })
    )
    return MessageAccepted(message_id=message.message_id)
    



@app.get(
    "/messages/{message_id}/events",
    dependencies=[Depends(authenticate_message_response_stream_access)],
    response_class=EventSourceResponse,
)
async def stream_reply(
    message_id: UUID,
    request: Request,
    last_event_id: Annotated[RedisEntryId | None, Header()] = None,
    after: RedisEntryId | None = None,
) -> AsyncGenerator[ServerSentEvent]:
    redis_client: Redis | RedisCluster = request.app.state.redis
    key = f"reply:{message_id}"
    cursor = last_event_id or after or "0-0"
    
    while True:
        streams = await redis_client.xread({key: cursor}, count=100, block=2000)
        for _, entries in streams:
            for cursor, fields in entries:
                if fields["type"] == "delta":
                    yield ServerSentEvent(event="delta", id=cursor, data={"text": fields["text"]})
                elif fields["type"] == "done":
                    # Keep the last delta as the resume point so completion can be replayed.
                    yield ServerSentEvent(event="done", data={})
                    return







# endpoint that creates a customer_user, which is any person on the internet who wants to reach customer support service for a particular organization. If the organization does not exist, the customer wont be able to talk to anybody. 
@app.post(
    "/customer_users/",
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_200_OK: {"model": CustomerUserResponse}},
)
def create_customer_user(
    body: CustomerUserIn,
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
    session: Annotated[Session, Depends(get_session)],
) -> CustomerUserResponse:
    # Serialize lookups and inserts for the same organization and email until commit.
    lock_key = f"customer_user:{body.organization_id}:{body.email}"
    session.exec(select(func.pg_advisory_xact_lock(func.hashtextextended(lock_key, 0)))).one()

    customer = session.exec(
        select(CustomerUser)
        .where(CustomerUser.organization_id == body.organization_id, CustomerUser.email == body.email)
        .order_by(CustomerUser.id)
        .limit(1)
    ).first()
    thread = None
    
    
    # Verify the existing customer's session before reusing their thread.
    if customer is not None:
        token = request.cookies.get(CUSTOMER_SESSION_COOKIE)
        if not token or session.exec(
            select(CustomerSession.id).where(
                CustomerSession.id == CustomerSession.hash_token(token),
                CustomerSession.customer_user_id == customer.id,
                CustomerSession.expires_at > func.clock_timestamp(),
            )
        ).first() is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email verification required")

        thread = session.exec(
            select(Thread)
            .where(Thread.customer_user_id == customer.id)
            .order_by(col(Thread.created_at).desc(), col(Thread.id).desc())
            .limit(1)
        ).first()
        response.status_code = status.HTTP_200_OK

    new_token = None
    thread_event = None
    try:
        if customer is None:
            customer = CustomerUser(**body.model_dump())
            session.add(customer)
            session.flush()
            customer_session, new_token = CustomerSession.issue(customer.id)
            session.add(customer_session)

        if thread is None:
            thread = Thread(customer_user_id=customer.id)
            session.add(thread)
            # Get the database-generated timestamp before commit expires the ORM objects.
            session.flush()
            if thread.created_at is None:
                raise RuntimeError("Missing creation time for new thread")
            thread_event = ThreadCreatedEvent(
                thread=DashboardThread(
                    thread_id=thread.id,
                    thread_status=thread.thread_status,
                    customer_user_id=customer.id,
                    customer_name=customer.name,
                    created_at=thread.created_at,
                    latest_message_text=None,
                    latest_message_at=None,
                )
            )

        customer_response = CustomerUserResponse(
            id=customer.id,
            organization_id=customer.organization_id,
            email=customer.email,
            name=customer.name,
            thread_id=thread.id,
        )
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if isinstance(error.orig, ForeignKeyViolation):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Organization not found") from error
        raise

    if new_token is not None:
        set_customer_session_cookie(request, response, new_token)

    if thread_event is not None:
        background_tasks.add_task(
            publish_dashboard_event,
            request.app.state.redis,
            customer_response.organization_id,
            thread_event,
        )

    return customer_response
