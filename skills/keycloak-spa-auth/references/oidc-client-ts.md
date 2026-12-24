# A non-Keycloak identity provider: oidc-client-ts

## Contents

- [`src/app/oidc.ts`](#srcappoidcts)
- [Defaults and behaviour in 3.5](#defaults-and-behaviour-in-35)
- [`src/app/oidc.dom.test.ts`](#srcappoidcdomtestts)

`oidc-client-ts` 3.5 behind the same `IdentityProvider` contract, so `createSession`, the guard,
`configureApi` and every route test stay as they are. Swap `startKeycloak(...)` for
`startOidc({ authority: \`${env.authOrigin}/<issuer path>\`, clientId: "app-spa" })` in `main.tsx`.

keycloak-js also accepts another provider (`new Keycloak({ oidcProvider: <issuer URL>, clientId })`,
which reads the discovery document), but it decodes every token as a JWT, the refresh token
included: a provider that issues an opaque refresh token fails the sign-in with
`Unable to decode token, payload not found.` Use it only with a provider whose access and refresh
tokens are both JWTs; check one token response before choosing.

## `src/app/oidc.ts`

```ts,verify
// file: src/app/oidc.ts
import {
  ErrorResponse,
  InMemoryWebStorage,
  type User,
  UserManager,
  WebStorageStateStore,
} from "oidc-client-ts";
import { sameOriginPath } from "@/shared/lib/safe-url";
import type { IdentityProvider } from "./session";

// Prefixed with Vite's `base`: two apps under one origin share a tab's sessionStorage.
const SIGNED_OUT_KEY = `${import.meta.env.BASE_URL}auth.signed-out`;

/** The same contract as `startKeycloak`, for an identity provider other than Keycloak. */
export async function startOidc(settings: {
  authority: string;
  clientId: string;
}): Promise<IdentityProvider> {
  // The one URI registered for sign-in and sign-out: the app's root under Vite's `base`.
  const appUrl = new URL(import.meta.env.BASE_URL, location.origin);
  const manager = new UserManager({
    authority: settings.authority,
    client_id: settings.clientId,
    redirect_uri: appUrl.href,
    post_logout_redirect_uri: appUrl.href,
    // The defaults keep the tokens in sessionStorage and renew them on a timer forever.
    userStore: new WebStorageStateStore({ store: new InMemoryWebStorage() }),
    automaticSilentRenew: false,
    // The default, the query string, puts the code and state in the app server's access log.
    response_mode: "fragment",
  });
  let user: User | null = null;
  // The answer arrives only at the app's root, in the fragment.
  const answer = new URLSearchParams(
    location.pathname === appUrl.pathname ? location.hash.slice(1) : "",
  );
  const state = answer.has("code") || answer.has("error") ? answer.get("state") : null;
  // An answer to a sign-in this browser never started (a crafted or stale link) is dropped, as
  // keycloak-js does; signinRedirectCallback would reject it on every reload of that URL.
  if (state && !localStorage.getItem(`oidc.${state}`)) {
    history.replaceState(history.state, "", appUrl);
  } else if (state) {
    user = await manager.signinRedirectCallback(location.href);
    // `.` resolves the router path below the app's root.
    const returnTo = typeof user.state === "string" ? user.state : null;
    const reopenAt = new URL(`.${sameOriginPath(returnTo)}`, appUrl);
    history.replaceState(history.state, "", reopenAt);
  }
  const justSignedOut = take(SIGNED_OUT_KEY) !== null && !user;

  // oidc-client-ts runs concurrent refreshes in parallel; a rotated refresh token survives only one.
  let renewing: Promise<void> | undefined;
  const renew = async () => {
    // Without one, signinSilent() opens a hidden iframe at redirect_uri, which the CSP blocks.
    if (!user?.refresh_token) {
      user = null;
      return;
    }
    try {
      user = await manager.signinSilent();
    } catch (error) {
      // Refused (invalid_grant): the session ended. A network error keeps the token for the API.
      if (error instanceof ErrorResponse) user = null;
    }
  };

  return {
    userId: () => user?.profile.sub,
    async token(minValidity) {
      if (!user) return undefined;
      if (minValidity === -1 || (user.expires_in ?? 0) < Math.max(minValidity, 5)) {
        renewing ??= renew().finally(() => {
          renewing = undefined;
        });
        await renewing;
      }
      return user?.access_token;
    },
    async signIn(returnTo) {
      await manager.signinRedirect({ state: returnTo, redirectMethod: "replace" });
      return new Promise<never>(() => {});
    },
    async signOut() {
      const endpoint = await manager.metadataService.getEndSessionEndpoint();
      if (!endpoint) throw new Error("The identity provider has no end_session_endpoint");
      // The page the provider sends back reads it and tells the other tabs.
      save(SIGNED_OUT_KEY, "1");
      // A form POST, as keycloak-js does: signoutRedirect() puts the ID token in the URL's query.
      const form = document.createElement("form");
      form.method = "post";
      form.action = endpoint;
      const fields = {
        id_token_hint: user?.id_token ?? "",
        client_id: settings.clientId,
        post_logout_redirect_uri: appUrl.href,
      };
      for (const [name, value] of Object.entries(fields)) {
        const input = document.createElement("input");
        input.type = "hidden";
        input.name = name;
        input.value = value;
        form.append(input);
      }
      document.body.append(form);
      form.submit();
      return new Promise<never>(() => {});
    },
    justSignedOut,
  };
}

function save(key: string, value: string) {
  try {
    sessionStorage.setItem(key, value);
  } catch {
    // Storage blocked: other tabs learn at their next refresh.
  }
}

function take(key: string) {
  try {
    const value = sessionStorage.getItem(key);
    sessionStorage.removeItem(key);
    return value;
  } catch {
    return null;
  }
}
```

## Defaults and behaviour in 3.5

Read in `oidc-client-ts` 3.5.0 `dist/esm/oidc-client-ts.js`; the rows marked (run) are asserted by
`src/app/oidc.dom.test.ts` against a fake provider. The scaffold's end-to-end suite and the
auth-tests reference's sign-out spec passed with `startOidc` against Keycloak 26.8 used as a plain
OpenID provider (its issuer URL): sign-in, a refresh near expiry, sign-out by form POST, three tabs.

| Default or behaviour | Why it is overridden or relied on |
|---|---|
| `userStore`: `sessionStorage` | tokens stay in memory: `WebStorageStateStore` over `InMemoryWebStorage` |
| `automaticSilentRenew: true` | a timer one minute before expiry renews forever and keeps idle tabs signed in; renew on demand instead |
| `stateStore`: `localStorage` | kept: only the request state with its return path and PKCE verifier, under `oidc.<state>`, removed on the callback |
| `response_mode`: unset | the provider's default for the code flow, the query string, which puts `code` and `state` in the app server's access log: set to `"fragment"`. The answer is read only at the app's root, from the fragment, by `state` plus `code` or `error`; a page's own `?state=` is left alone (run) |
| `signinRedirectCallback()` with an unknown `state` | rejects with `No matching state found in storage`, so a crafted or stale link would stop the app from starting on every load. `startOidc` drops an answer whose `state` has no `oidc.<state>` entry in `localStorage` (the `stateStore` prefix) and starts signed out (run) |
| `monitorSession: false` | kept: the check-session iframe needs third-party cookies |
| `signinSilent()` | uses the refresh token when the user has one. Without one it falls back to a hidden `prompt=none` iframe at `silent_redirect_uri`, which defaults to `redirect_uri`; the CSP blocks it and the call waits `silentRequestTimeoutInSeconds` (10). So `renew` ends the session itself and never calls it without a refresh token (run) |
| concurrent `signinSilent()` | not serialized by the library: two parallel refreshes spend a rotated refresh token twice, so `renew` is single-flight |
| `ErrorResponse` | thrown for an error answer from the provider (`invalid_grant`): the session ended (run) |
| `signoutRedirect()` | a GET with `id_token_hint` in the query, and no POST option: `signOut` posts a form to the discovery document's `end_session_endpoint` instead, as keycloak-js does, and the CSP's `form-action` names the provider's origin (session-module reference) |
| `state` | kept in `localStorage` under `oidc.<state>`, so the provider sees only the id, and returned on `User.state`: the return path, still checked with `sameOriginPath` (run) |

Older examples keep the defaults: tokens in `sessionStorage` and `automaticSilentRenew: true`. Here
the user store is `InMemoryWebStorage` and a token renews on demand.

The provider must issue refresh tokens to a public client with rotation, list the app's root URL
exactly as a redirect and post-logout URI, like the Keycloak client, accept `response_mode=fragment`
for the code flow, and accept the RP-initiated logout by POST (OpenID Connect RP-Initiated Logout
requires it of a provider).

## `src/app/oidc.dom.test.ts`

MSW answers the discovery document and the token endpoint; a stubbed `location` records where the
page would go, as in the keycloak-js tests.

```ts,verify,test
// file: src/app/oidc.dom.test.ts
import { HttpResponse, http } from "msw";
import { beforeEach, expect, test, vi } from "vitest";
import { server } from "@/test/server";
import { startOidc } from "./oidc";

const authority = "https://idp.test";
const settings = { authority, clientId: "app-spa" };
const replace = vi.fn<(url: string) => void>();

const base64url = (value: object) =>
  btoa(JSON.stringify(value)).replaceAll("=", "").replaceAll("+", "-").replaceAll("/", "_");
const jwt = (claims: object) => `${base64url({ alg: "none" })}.${base64url(claims)}.`;

/** The token endpoint: the code exchange gets `first`, a refresh gets `refresh`. */
function tokenEndpoint(first: object, refresh: () => Response) {
  server.use(
    http.post(`${authority}/token`, async ({ request }) => {
      const grantType = new URLSearchParams(await request.text()).get("grant_type");
      if (grantType === "refresh_token") return refresh();
      return HttpResponse.json({
        id_token: jwt({ sub: "user-1" }),
        access_token: "a1",
        token_type: "Bearer",
        expires_in: 300,
        ...first,
      });
    }),
  );
}

/** Signs in through a simulated round trip to the provider and back to the app's root. */
async function signIn(returnTo: string, tokens: object, refresh = () => HttpResponse.error()) {
  void (await startOidc(settings)).signIn(returnTo);
  await vi.waitFor(() => expect(replace).toHaveBeenCalled());
  const state = new URL(replace.mock.lastCall?.[0] ?? "").searchParams.get("state") ?? "";
  tokenEndpoint(tokens, refresh);
  history.replaceState(null, "", `/#${new URLSearchParams({ state, code: "code-1" })}`);
  return startOidc(settings);
}

beforeEach(() => {
  history.replaceState(null, "", "/");
  document.body.replaceChildren();
  replace.mockReset();
  // jsdom cannot navigate; the test reads the form the sign-out appended.
  vi.spyOn(HTMLFormElement.prototype, "submit").mockImplementation(() => {});
  const page = location;
  vi.stubGlobal("location", {
    get href() {
      return page.href;
    },
    get origin() {
      return page.origin;
    },
    get pathname() {
      return page.pathname;
    },
    get search() {
      return page.search;
    },
    get hash() {
      return page.hash;
    },
    replace,
  });
  server.use(
    http.get(`${authority}/.well-known/openid-configuration`, () =>
      HttpResponse.json({
        issuer: authority,
        authorization_endpoint: `${authority}/authorize`,
        token_endpoint: `${authority}/token`,
        end_session_endpoint: `${authority}/logout`,
      }),
    ),
  );
});

test("a page's own ?state= search param is not a sign-in answer", async () => {
  history.replaceState(null, "", "/orders?state=shipped");

  const provider = await startOidc(settings);

  expect(provider.userId()).toBeUndefined();
  expect(location.pathname + location.search).toBe("/orders?state=shipped");
});

test("the answer at the app's root signs in and reopens the saved path", async () => {
  const provider = await signIn("/orders/7?tab=items", { refresh_token: "r1" });

  expect(provider.userId()).toBe("user-1");
  expect(location.pathname + location.search + location.hash).toBe("/orders/7?tab=items");
  const request = new URL(replace.mock.calls[0]?.[0] ?? "");
  expect(request.searchParams.get("response_mode")).toBe("fragment");
});

test("an answer to a sign-in this browser never started is dropped, and the app starts", async () => {
  // What a crafted or stale link carries: no sign-in was started in this browser.
  history.replaceState(null, "", "/#state=attacker&code=whatever");

  const provider = await startOidc(settings);

  expect(provider.userId()).toBeUndefined();
  expect(location.pathname + location.search + location.hash).toBe("/");
});

test("without a refresh token, a renewal ends the session instead of opening an iframe", async () => {
  const provider = await signIn("/", {});

  expect(await provider.token(-1)).toBeUndefined();
  expect(provider.userId()).toBeUndefined();
  expect(document.querySelector("iframe")).toBeNull();
});

test("a refused refresh ends the session", async () => {
  const provider = await signIn("/", { refresh_token: "r1" }, () =>
    HttpResponse.json({ error: "invalid_grant" }, { status: 400 }),
  );

  expect(await provider.token(-1)).toBeUndefined();
  expect(provider.userId()).toBeUndefined();
});

test("sign-out posts the ID token hint in a form body, and only the page it returns to reports it", async () => {
  const provider = await signIn("/", { refresh_token: "r1" });

  void provider.signOut();
  await vi.waitFor(() => expect(HTMLFormElement.prototype.submit).toHaveBeenCalledOnce());
  const form = document.querySelector("form");
  expect(form?.method).toBe("post");
  expect(form?.action).toBe(`${authority}/logout`);
  expect(Object.fromEntries(new FormData(form ?? undefined))).toEqual({
    id_token_hint: expect.stringMatching(/^ey/),
    client_id: "app-spa",
    post_logout_redirect_uri: `${location.origin}/`,
  });
  expect(replace).toHaveBeenCalledOnce();
  history.replaceState(null, "", "/");

  expect((await startOidc(settings)).justSignedOut).toBe(true);
  expect((await startOidc(settings)).justSignedOut).toBe(false);
});
```
