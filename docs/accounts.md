# Student account and profile API

Phase 2A implements six operations under `/api/v1`. Use relative URLs through the same origin as the web app. FastAPI publishes the schemas at `/openapi.json`.

| Method and path | Input | Success |
| --- | --- | --- |
| POST `/auth/register` | JSON with `full_name`, `email`, `password` | 201, identity and new session cookie |
| POST `/auth/login` | JSON with `email`, `password` | 200, identity and new session cookie |
| GET `/auth/me` | Session cookie | 200, identity including the current CSRF token |
| POST `/auth/logout` | Cookie and CSRF header, empty body | 204, revoked session and expired cookie |
| GET `/profile` | Session cookie | 200, own profile. A missing profile returns 404 `profile_missing` |
| PUT `/profile` | Cookie, CSRF header and full profile JSON | 200, created or replaced profile |

## Phase 2B client contract

- Use `fetch` with `credentials: "same-origin"` and `Content-Type: application/json` for JSON bodies. The browser supplies the exact `Origin` on writes. Missing or different origins are rejected, including on registration and login. No cross-origin credentials are enabled.
- The identity JSON contains `id` (UUID string), `full_name`, `email` and `csrf_token`. Keep the CSRF value in memory. Refresh it with `GET /auth/me` on reload. Send it as `X-CSRF-Token` on logout and profile writes. Clear local identity on logout or 401. Never persist credentials in browser storage.
- Trim full names to 1–120 printable characters. Email validation checks syntax, normalizes the domain and lowercases the entire ASCII address. It does not verify ownership. Registration passwords must contain 12–128 characters and some non-whitespace content. Preserve password whitespace.
- The profile object requires `college_name` (1–200 characters), `degree` (1–100), `department` (1–120), `graduation_year` (integer 1900–2100) and `technical_skills` (array of up to 50 distinct strings, each 1–64 characters). Text is trimmed and printable. Skills are compared case-insensitively. An empty list is valid. Send all fields on each PUT. Extra fields, including ownership IDs, are rejected.
- Errors contain `code`, `message` and `request_id`. Handle 401 `invalid_credentials` or `unauthorized`, 403 `origin_rejected` or `csrf_invalid`, 404 `profile_missing`, 409 `email_unavailable`, 422 `invalid_input`, 429 `rate_limited` and 503 `database_unavailable`. Validation errors omit submitted values. Private responses use `Cache-Control: no-store`.

## Security and configuration

Passwords use Argon2id with random salts, 64 MiB memory, three iterations and parallelism two. Unknown accounts use a dummy hash check. PostgreSQL enforces unique normalized emails. Registration uses an atomic insert and issues the session in the same transaction. A profile uses the authenticated account UUID as its primary and foreign key.

Each session uses 32 random bytes encoded as an opaque token. PostgreSQL stores its SHA-256 digest, owner, expiry and revocation timestamp. A separate domain-prefixed digest of the token supplies the CSRF value. The server checks expiry and revocation on each request. Login and registration rotate the browser's existing session. Logout revokes the current session only.

| Setting | Local default | Production |
| --- | --- | --- |
| `PLACEPILOT_ENVIRONMENT` | `development` | Set `production` |
| `PLACEPILOT_WEB_ORIGIN` | `http://127.0.0.1:5173` | Exact HTTPS origin without a path. Serve the API under the same origin |
| `PLACEPILOT_SESSION_HOURS` | 12 hours, fixed expiry | 1–168 hours |
| Cookie | `placepilot_session` on loopback HTTP | `__Host-placepilot` with Secure |

Both cookies are host-only with HttpOnly, SameSite=Strict and Path=/. Production configuration rejects HTTP. Use a trusted reverse proxy for HTTPS and client addresses. Keep request bodies, cookies and sensitive headers out of logs.

Registration and login share a process-local limit of 10 attempts per peer and normalized email and 60 per peer per minute. Counters reset on restart and are independent across workers. This is basic abuse protection for a single process. Email verification and password recovery need a real mail service. Session cleanup and retention policy remain open. Company and role selection belongs to Phase 3.
