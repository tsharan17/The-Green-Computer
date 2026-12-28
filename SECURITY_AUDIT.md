# Security audit: attacks on the service (2026-12-28)

Every server route, parser and limit was read, then attacked on a throwaway local copy with the hosted
settings. Hosting, DNS and repository settings were checked read-only. Nothing was attacked on the live site.
This is a self-review, not an outside penetration test, and it cannot prove that no weakness is left.

| # | Weakness | Severity | Status |
|---|---|---|---|
| 1 | The nightly database backup showed success but was skipped every night, because its two secrets are not set | High | The job now fails until they are set. **Open: run `scripts/setup_backups.ps1`** |
| 2 | A read-only API token could invite an owner to a team, rename it, change how long data is kept and trigger that deletion | High | Fixed |
| 3 | One small crafted file (200 KB) could hang the only server: 11 patterns in the chip, board and report readers | High (availability) | Fixed, and such files are now read in a separate process that is stopped after 20 s |
| 4 | A 400-byte YAML file with nested references could unfold into gigabytes | Medium | Fixed: references refused |
| 5 | With a stolen session, the account password could be guessed without limit (change password, delete account) | Medium | Fixed: 10 tries in 15 minutes |
| 6 | An API token could sign out sessions and, with the password, change it, turn off two-step sign-in or delete the account | Medium | Fixed: browser sign-in only |
| 7 | An account could fill the shared database with traces, devices, exports and other records | Medium | Fixed: caps per workspace |
| 8 | Team invitations could carry a stranger's link, sent from our address | Medium | Fixed: links are removed |
| 9 | No limit on ordinary requests or uploads per account | Medium | Fixed |
| 10 | The model-run process received every server secret | Low (off on the hosted service) | Fixed |
| 11 | Names from uploaded files could start a formula in exported spreadsheets | Low | Fixed |
| 12 | Deeply nested YAML and JSON caused a server error | Low | Fixed |
| 13 | The container's base images were pinned to old releases | Low | Fixed: follow the release line |
| 14 | No warning to the owner when a password, two-step sign-in or full-access token changes | Low | Fixed: an email is sent |
| 15 | Anyone with write access could push to `main` without passing checks | Medium | Fixed: pull request and five passing checks required |
| 16 | The default build account in Google Cloud had the broad Editor role | Low | Fixed: it keeps only the build role |
| 17 | DNSSEC is off for the domain | Low | **Open**: Hostinger does not offer it with its own nameservers |
| 18 | One server copy, no paid traffic filter: a large flood can make the site slow or unreachable | Medium | Accepted for now; it also caps the bill |
| 19 | Saved analyses counted towards a daily limit but not a total one | Low | Fixed: 1000 per workspace |
| 20 | Secret scanning and vulnerability alerts were off for the public repository | Medium | Fixed: both on, and pushes that contain a known kind of secret are refused |

New standing checks: CodeQL on every pull request and weekly, Dependabot update requests, and the attacks
above as tests (`backend/tests/api/test_hardening.py`, `backend/tests/engine/test_hostile_files.py`).

---

# Domain and link reputation (2026-12-28)

Why X refuses links to thegreencomputer.com, and whether the site or its code is the cause. Method: code
review, read-only checks of the live site, dependency audits, git history scan and public reputation
services. This is a self-review, not an outside penetration test. Fixes: [SECURITY_REMEDIATION.md](SECURITY_REMEDIATION.md).
Live results: [DOMAIN_VERIFICATION.md](DOMAIN_VERIFICATION.md).

## Root cause

**The block most likely comes from the domain's past, not from this site.** X uses outside security vendors
to judge links, and eight vendors currently call the domain phishing.

| Date | What happened | Source |
|---|---|---|
| 2022-09-23 | Someone else registers the domain at another registrar | WHOIS history |
| 2023-10-25 | It points to a server that has nothing to do with this project | VirusTotal passive DNS |
| 2023-10-29 | It is in a list named "CERT.PL list of malicious domains"; two more lists follow by December | AlienVault OTX |
| 2024-09 to 10 | The registration lapses and the domain is deleted | WHOIS history |
| 2024-12-25 | It is in "Phishing Army Blocklist Extended" | AlienVault OTX |
| 2026-12-24 | This project registers it as a new domain | registry record |
| 2026-12-28 | 8 of 92 vendors on VirusTotal say phishing | VirusTotal |

Two things add to it: the domain is four days old, which filters distrust (alphaMountain labels it "Newly
Registered" as well), and an AI tool with a sign-in page on a new domain looks like many phishing sites.

What is inferred: X does not say which vendor or rule it used, and the lists do not show what the old site
contained. The dates show only that the listings came before this project.

**No code change can remove an existing reputation block.** The vendors and X have to do that.

## Findings

No critical or high vulnerability was found.

| # | Finding | Severity | Status |
|---|---|---|---|
| 1 | Domain flagged as phishing by 8 vendors | High (reach) | **Open**: needs the vendors and X |
| 2 | The same pages answered on two addresses, with no redirect | Low | Fixed, not released |
| 3 | The security policy allowed Razorpay's hosts although payments are off | Low | Fixed, not released |
| 4 | No About page, and no contact in the page's HTML without JavaScript | Low | Fixed, not released |
| 5 | No `security.txt` | Low | Fixed, not released |
| 6 | Vite 6.4.5 development server advisory (GHSA-p4f5-76q4-ffq7) | Low, never shipped | Fixed: 6.4.6 |
| 7 | Other development-only npm advisories (vitest's tooling) | Info, never shipped | Open: needs a major vitest update |
| 8 | GHSA-rr9w-vmjp-9cg9 in Pillow is on the ignore list of `pip-audit` | Info | Accepted earlier; review at each update |
| 9 | The first http request to the bare domain takes two redirects | Info | Accepted: set by the hosting |
| 10 | Legal texts are marked as drafts awaiting legal review | Info | Open: needs a lawyer |

## The 18 points checked

| Point | Result |
|---|---|
| Malware-like JavaScript | None. No `eval`, no obfuscation, no injected HTML in the app's own code |
| External and open redirects | None. 9 probes on each address stay on the site |
| Third-party and tracking scripts | None load. Razorpay Checkout is built in but switched off |
| Secrets | None in the files, in git history or in the live JavaScript |
| Sign-in and sessions | scrypt passwords, hashed session tokens, two-step sign-in, sessions can be revoked |
| Cross-site scripting | React escaping, escaped reports, no inline scripts allowed |
| SQL injection | Queries go through SQLAlchemy; the only raw query in the app is `SELECT 1` |
| Uploads | Size limits, code-carrying formats refused, stored by content hash, never executed by the server |
| Admin routes | Refused without a 32+ character token; constant-time comparison, limited tries |
| Executables | None tracked, only readable scripts |
| Dependencies | `pip-audit`: none known apart from the ignored one; `npm audit` for shipped packages: 0 |
| CORS | Not enabled: other sites cannot read answers |
| Cookies | HttpOnly, Secure, SameSite=Lax |
| Error messages | A request number, never a stack trace |
| Mixed content | None |
| URL parameters and redirect chains | `next`, `url` and similar are ignored |
| Different answers by visitor type | None: crawlers and browsers get the same bytes |
| Docker and deployment | Non-root user, pinned versions, secrets in Google Secret Manager, not in files |

## Reasons a link filter can be wrong about this site

- Old listings copied from vendor to vendor. G-Data and others are known to reuse partners' data, so one
  correction can clear several, but that is not guaranteed.
- A very new domain with little traffic.
- The page needs JavaScript, so a simple scanner sees little text. It now also shows who runs the site.

---

# Earlier audit: public beta (2026-12-07)

Kept as written. The site has since moved from Render to Google Cloud Run.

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
