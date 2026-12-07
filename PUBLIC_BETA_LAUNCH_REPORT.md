# Public beta launch report (2026-12-07)

Branch `public-beta`, not yet committed or deployed. Production is still `main` at c74b6d9.

## A. What changed

**Public beta notice**
- "PUBLIC BETA" badge next to the name (public pages and the signed-in app).
- Banner with the agreed copy and a "Share Feedback" button; it can be hidden (remembered in the
  browser).
- "About Public Beta" section on the landing page with the agreed text and the disclaimer, also in
  the no-JavaScript HTML for crawlers.

**Feedback**
- Dialog with type, description (10–4000 characters), optional 1–5 rating, optional name and email,
  and the agreed thank-you message with a reference such as `FB-1A2B3C4D`.
- Stored in the existing database (new `feedback` table) and readable by the owner at
  `GET /api/v1/admin/feedback` with `Authorization: Bearer <GC_ADMIN_TOKEN>`.

**Buy Me a Coffee (Razorpay Standard Checkout, ₹90)**
- "☕ Buy me a coffee" in the top bar and a footer block with the agreed copy and "Buy Me a Coffee - ₹90".
- Dialog showing ₹90 and "Continue to Payment"; shows "Test mode: no real money is charged" with
  test keys.
- Server endpoints:

  | Endpoint | What it does |
  |---|---|
  | `GET /api/v1/support/coffee` | Whether contributions are on, plus the public key id |
  | `POST /api/v1/support/coffee/order` | Creates a Razorpay order for exactly ₹90 |
  | `POST /api/v1/support/coffee/verify` | Checks the signature and confirms the payment with Razorpay |
  | `POST /api/v1/support/coffee/webhook` | Receives Razorpay's events |
  | `GET /api/v1/admin/contributions` | The owner's list of contributions |

- Hidden entirely until `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` are set.
- New tables: `contributions` and `payment_events`, in migration 0014. It only creates tables;
  nothing existing is changed or dropped.

**Security**
- API docs off in production.
- Safer ONNX error text.
- Permissions-Policy, `frame-ancestors`, no-cache HTML.
- Tighter `.dockerignore`.
- Details in [SECURITY_AUDIT.md](SECURITY_AUDIT.md).

**Legal**
- Terms (new "Public beta" section, optional contributions), Privacy (feedback, contributions,
  Razorpay, no third-party AI, retention) and the data summary.
- Terms and Privacy are now version 2026-12-07, so **every existing user is asked to accept the
  new versions at their next sign-in**.

**UI fixes found in testing**
- The feedback box's accessible name no longer includes the "0 / 4000" counter.
- Closed dialogs no longer leave hidden form fields in the page.

## B. Usage limits (hosted)

The limits that apply on the hosted site (`GC_HOSTED=1`), per IP address unless noted:

| Area | Limit |
|---|---|
| Analyses | 30 per minute; 300 runs per day per user; 2 at a time on the server |
| Uploads | 50 MB per file; 150 MB storage per workspace; 2 MB JSON bodies |
| Sign-up / sign-in | 10 sign-ups per hour; sign-in limited per email and per email+IP |
| Password reset, email verification, two-step codes | Separate small limits each |
| Datasheet search | 5 per hour |
| Feedback | 5 per 10 minutes, 20 per day |
| Coffee | 10 orders per hour, 30 payment checks per hour |
| Admin | 30 requests per 15 minutes |

All of these can be changed with environment variables, without code changes.

## C. Tests

PASS means it was run in this session and passed. NOT RUN means it was not.

| Test | Result |
|---|---|
| Backend pytest (whole suite) | PASS: 365 passed, 2 skipped |
| Backend public-beta tests (feedback, coffee, webhook, admin, headers) | PASS: 29 tests |
| Route access test (only listed routes work without a session) | PASS |
| CSRF test for every state-changing route | PASS |
| ruff, mypy | PASS |
| Frontend typecheck, lint, unit tests | PASS: 7 tests |
| Playwright e2e, whole suite | PASS: 23 tests |
| E2e: beta banner, badge, About section, banner hiding | PASS |
| E2e: feedback validation, submission and reference, axe (no WCAG A/AA violations) | PASS |
| E2e: coffee success only after server verify (Razorpay stubbed) | PASS |
| E2e: verify failure, declined payment, closed window show no thanks | PASS |
| E2e: coffee dialog on a phone (375 px) | PASS |
| Manual: feedback in the browser, mobile layout | PASS |
| Razorpay **test mode** order creation with real test keys (localhost) | PASS: order created, Checkout opened, no CSP errors |
| Razorpay test payment completed and verified end to end | NOT RUN: to be done on the deployed site |
| Razorpay webhook from Razorpay's servers | NOT RUN: needs the deployed URL |
| Razorpay live mode | NOT RUN: not to be enabled before the above pass |
| Migration 0014 on PostgreSQL | NOT RUN locally: CI runs the Postgres tests on push |
| `npm audit --omit=dev`, `pip-audit` on the lock file | PASS: none found |
| Built UI: no source maps, no secrets | PASS |

## D. Deploying

Order of steps. Each needs your approval:

1. Commit on `public-beta`, push, open a PR to `main`, wait for CI (includes Postgres).
2. Merge to `main`.
3. In Render: Blueprint → **Manual sync**. It asks for the three `RAZORPAY_*` values (paste the
   **test** keys; the webhook secret can wait until step 5) and creates `GC_ADMIN_TOKEN`.
4. Render: Manual Deploy → Deploy latest commit. Start-up runs migration 0014 (new tables only).
5. Razorpay Dashboard (Test Mode) → Webhooks → Add:
   - URL: `https://the-green-computer.onrender.com/api/v1/support/coffee/webhook`
   - Events: `payment.captured`, `order.paid`, `refund.processed`
   - Secret: choose one, and put the same value in Render as `RAZORPAY_WEBHOOK_SECRET`. Redeploy.
6. Make one test payment on the live site (Netbanking → any bank → Success). Then check
   `/api/v1/admin/contributions` shows it once, and Razorpay's onboarding step turns green.

While test keys are set, every visitor sees the coffee button and its "no real money" note.

## E. Manual actions for the owner

- Paste the Razorpay keys in Render (step 3) and create the webhook (step 5).
- **Before live mode:**
  - complete Razorpay KYC and website verification;
  - publish the pages Razorpay requires (refund/cancellation policy, contact details).
- **Refund policy:** decide what you offer for contributions. The terms currently only say to
  write in with the payment id if you paid by mistake or were charged twice. They promise no refund
  timeline.
- **Legal review:**
  - The documents are marked as drafts awaiting professional review. Retention of payment records
    is stated as "as long as the law requires"; confirm the period with your accountant or lawyer.
  - The operator is named as "T Sharan". If you trade under a business name, or Razorpay requires a
    registered entity, update `OPERATOR` and the documents.
- **Admin token:** after the Blueprint sync, read `GC_ADMIN_TOKEN` in Render's Environment tab when
  you want to read feedback; never share it.
- Optional: update vitest (dev-only advisories).

## F. Known limits

- Free Render instance sleeps after 15 idle minutes; the first visit after that is slow.
- Feedback has no in-app admin screen; it is read through the admin API.
- The coffee flow cannot be completed in Claude's in-app browser (Razorpay's frame does not show
  there). It works in normal browsers.

## G. Final status

**READY AFTER MANUAL CONFIGURATION.** The code and tests are done. Before it is complete:
- deploy with your approval;
- configure the Razorpay test keys and webhook;
- complete one test payment on the live site.

Live payments additionally need Razorpay KYC, a refund policy and switching to live keys.
