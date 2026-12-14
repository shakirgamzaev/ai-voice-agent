import { auth } from "#lib/auth.js";
import { svelteKitHandler } from "better-auth/svelte-kit";
import { building, dev } from "$app/env";
import { BETTER_AUTH_URL } from "$app/env/private";
import { redirect } from "@sveltejs/kit";

// The signed-in user's role in the given organization, e.g. "owner", "admin" or "member".
async function getOrganizationRole(headers: Headers, organizationId: string) {
    const { role } = await auth.api.getActiveMemberRole({
        headers,
        query: { organizationId }
    });
    return role;
}

export async function handle({ event, resolve }) {
    // Vite advertises 127.0.0.1, but Better Auth handles requests only on its configured origin.
    if (dev && event.route.id && event.request.method === "GET" && event.url.hostname === "127.0.0.1") {
        const target = new URL(event.url);
        target.hostname = "localhost";
        const authOrigin = new URL(BETTER_AUTH_URL).origin;
        if (target.origin === authOrigin) redirect(307, target, { external: [authOrigin] });
    }

    // Match on the resolved route, not the raw URL: an encoded path such as /%64ashboard
    // still resolves to /dashboard but would slip past a pathname string check.
    const routeId: string = event.route.id ?? '';
    const isRootPath = routeId === "/"
    const isDashboardRoute =
        routeId === '/dashboard' ||
        routeId.startsWith('/dashboard/');

    const isOrganizationCreateRoute =
        routeId === '/onboard' ||
        routeId.startsWith('/onboard/');

    // These routes require a valid session from the incoming request's cookies.
    if (!building && (isRootPath || isDashboardRoute || isOrganizationCreateRoute)) {
        const session = await auth.api.getSession({
            headers: event.request.headers
        });
        if (!session) {
            redirect(303, '/auth/sign-in');
        }

        const userOrganizations = await auth.api.listOrganizations({
            headers: event.request.headers
        });
        const hasOrganization = userOrganizations.length > 0;

        // A signed-in user without an organization can only be on the onboard page.
        if (!hasOrganization && !isOrganizationCreateRoute) {
            redirect(303, '/onboard');
        }
        // Once an organization exists, the root and onboard pages lead to the dashboard.
        if (hasOrganization && !isDashboardRoute) {
            redirect(303, '/dashboard/conversations');
        }

        const organization =
            userOrganizations.find((org) => org.id === session.session.activeOrganizationId) ??
            userOrganizations[0];

        event.locals.user = session.user;
        event.locals.organization = organization;
        // The onboard page is reached without an organization, so there is no role to look up.
        if (organization) {
            event.locals.role = await getOrganizationRole(event.request.headers, organization.id);
        }
    }
    
    return svelteKitHandler({ event, resolve, auth, building });
}
