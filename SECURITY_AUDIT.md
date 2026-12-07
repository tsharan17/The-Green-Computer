# Security audit: public beta (2026-12-07)

Scope: the hosted product at https://the-green-computer.onrender.com and branch `public-beta`.
Method: code review, a read-only probe of production (GET requests only, no data changed), a scan
of git history, the automated test suites and the dependency audits. This is a self-review, not a
third-party penetration test, and it does not certify anything. The standing security model is
in [docs/security.md](docs/security.md).

## Summary

The existing design was already strong: scrypt passwords, hashed session tokens, CSRF header and
Origin checks, a strict CSP, database-backed rate limits, tenant isolation tests and a generic
error handler. The audit found **one real exposure in production** (public API docs), **one
information leak** (file paths in ONNX error messages) and some missing headers; all are fixed on
this branch. The new feedback and payment features were built to the same rules and are covered by
29 new backend tests and 5 new browser tests.

## Findings

| # | Finding | Severity | Status |
|---|---|---|---|
| 1 | `/docs`, `/redoc` and `/openapi.json` were public in production, listing every route and schema | Medium | **Fixed**: off in production unless `GC_PUBLIC_API_DOCS=1` |
| 2 | A bad ONNX upload echoed the parser's message, which can contain server file paths | Low | **Fixed**: first line only, paths replaced by `<file>`, 200 characters max |
| 3 | No `Permissions-Policy`, no `frame-ancestors` in the CSP, HTML cached by browsers | Low | **Fixed**: header added (camera, microphone, location etc. off), `frame-ancestors 'none'`, `Cache-Control: no-cache` on HTML |
| 4 | `.dockerignore` did not exclude `.env.*`, local databases, logs or dumps | Low | **Fixed**: they are excluded (`.env.example` kept) |
| 5 | Dev-only npm packages (vitest's tooling) have advisories | Info | Not shipped; production dependencies have none. Update vitest when convenient |
| 6 | Sign-up reveals whether an email is taken | Info | Known trade-off, documented in docs/security.md |

## What was checked

**Exposure (production, read-only probe before the fixes)**
- `/.env`, `/.git/config`, `/Dockerfile`, `/*.map`, the database file: not served (404).
- `/metrics`: bearer-token protected.
- Built UI (`backend/app/static`): 0 source maps, no `sourceMappingURL`, and none of these patterns:
  Razorpay keys, AWS keys, private keys, Brevo keys, database URLs, the admin token name, local
  paths. Only the Razorpay **key id** reaches the browser, from the server at run time.
- Errors: unhandled errors answer with a request id, not a stack trace (existing test).

**Secrets**
- Git history scan: only placeholders, local test databases and AWS's documented example key.
- All credentials come from environment variables. `.env` is gitignored and excluded from the
  Docker image. `render.yaml` marks the Razorpay values `sync: false` (pasted in the dashboard).

**API and access control**
- Every route was called without a session. Only the deliberate public ones answer, and a test
  now lists them with reasons: health, the auth flow, legal documents, worked examples, LLM
  estimate, feedback and coffee. The webhook is proven by its HMAC; admin views by a token.
- Every state-changing cookie request without the CSRF header is refused (existing test, now
  including the new routes).
- Admin endpoints (`/api/v1/admin/feedback`, `/admin/contributions`) answer 404 until
  `GC_ADMIN_TOKEN` (32+ characters) is set. They use a constant-time token comparison and allow
  30 tries per 15 minutes, and are left out of the API docs.

**Payments (Razorpay)**
- The amount is fixed on the server (9000 paise INR); the browser cannot send one.
- A payment is recorded only after (1) HMAC-SHA256 of `order_id|payment_id` with the key secret
  matches, and (2) the server fetches the order and the payment from Razorpay and finds our
  purpose, exactly ₹90 INR, the same order, and an authorized or captured status.
- Webhooks are checked with HMAC-SHA256 over the raw body, de-duplicated by event id, size-capped
  and rate limited; a wrong amount or a foreign payment is ignored.
- Razorpay's error text goes to the server log, not to the visitor. Card, UPI and bank details
  stay inside Razorpay's own window and never reach this server.
- The CSP allows only Razorpay's checkout, API and frame hosts in addition to the site itself.

**Feedback**
- Validation on the server (type, length 10–4000, at most 5 links, email format, page path
  allow-list), control characters stripped, rendered as text only.
- Spam: a hidden honeypot field (silently dropped), 5 per 10 minutes and 20 per day per address.
- Account deletion unlinks feedback and contributions from the account.

**Dependencies**
- `pip-audit` on `backend/requirements.lock`: no known vulnerabilities.
- `npm audit --omit=dev`: 0 vulnerabilities.

## Not covered / honest limits

- No external penetration test. The client-side code is delivered to browsers and can be read
  by anyone; minification is not protection, and nothing here claims the app cannot be copied.
- The Razorpay **live** mode and the webhook have not been exercised against Razorpay yet (test
  mode order creation has; see the launch report).
- Free hosting: Render free instances sleep and share CPU; availability is not guaranteed.
