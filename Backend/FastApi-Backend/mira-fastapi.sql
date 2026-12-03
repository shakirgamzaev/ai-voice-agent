BEGIN;

CREATE TABLE public.alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> b8032ad7863d

CREATE TABLE public.customer_user (
    id UUID NOT NULL, 
    organization_id TEXT NOT NULL, 
    email VARCHAR(254) NOT NULL, 
    name VARCHAR NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(organization_id) REFERENCES authentication.organization (id), 
    CONSTRAINT uq_customer_user_org_email UNIQUE (organization_id, email)
);

CREATE INDEX ix_public_customer_user_organization_id ON public.customer_user (organization_id);

INSERT INTO public.alembic_version (version_num) VALUES ('b8032ad7863d') RETURNING public.alembic_version.version_num;

-- Running upgrade b8032ad7863d -> 2949a6bb6f2b

CREATE TABLE public.threads (
    id UUID NOT NULL, 
    customer_user_id UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(customer_user_id) REFERENCES public.customer_user (id)
);

CREATE INDEX ix_public_threads_customer_user_id ON public.threads (customer_user_id);

CREATE TABLE public.messages (
    id UUID NOT NULL, 
    thread_id UUID NOT NULL, 
    role TEXT NOT NULL, 
    text TEXT NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    reply_to_message_id UUID, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_messages_role CHECK (role IN ('user', 'assistant')), 
    FOREIGN KEY(reply_to_message_id) REFERENCES public.messages (id), 
    FOREIGN KEY(thread_id) REFERENCES public.threads (id)
);

CREATE INDEX ix_public_messages_thread_id ON public.messages (thread_id);

UPDATE public.alembic_version SET version_num='2949a6bb6f2b' WHERE public.alembic_version.version_num = 'b8032ad7863d';

-- Running upgrade 2949a6bb6f2b -> 70c8a0ccc151

CREATE TABLE public.customer_sessions (
    id BYTEA NOT NULL, 
    customer_user_id UUID NOT NULL, 
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_customer_sessions_id_length CHECK (octet_length(id) = 64), 
    FOREIGN KEY(customer_user_id) REFERENCES public.customer_user (id)
);

CREATE INDEX ix_public_customer_sessions_customer_user_id ON public.customer_sessions (customer_user_id);

UPDATE public.alembic_version SET version_num='70c8a0ccc151' WHERE public.alembic_version.version_num = '2949a6bb6f2b';

COMMIT;

