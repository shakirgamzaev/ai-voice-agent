import { authClient } from "#lib/auth-client.ts"
import { browser } from "$app/env";
import { decodeJwt } from "jose";


let cachedToken: string | null = null;
let expiresAt: number = 0;

export async function requestJwtToken() {
    if (!browser) {
        throw new Error("JWT cache is browser side only")
    }
    if (cachedToken && expiresAt - Date.now() > 60_000) {
        return cachedToken
    }

    const {data, error} = await authClient.token()
    if (error) {
        throw error
    }
    const {exp} = decodeJwt(data.token)
    if (exp === undefined) {
        throw new Error("JWT is missing expiration timestamp");
    }

    cachedToken = data.token
    expiresAt = exp * 1000
    return data.token
}

export function clearJwtToken() {
    cachedToken = null
    expiresAt = 0
}