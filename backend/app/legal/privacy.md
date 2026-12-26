# Privacy Policy

**Draft, awaiting professional legal review.** This policy describes what The Green Computer stores
and sends as it is built and hosted today.

## 1. Who is responsible

The Green Computer is operated by **T Sharan**, who decides how your data is used. Contact:
{{contact}}.

## 2. What we store

| Data | Why | Where |
|---|---|---|
| Email address, optional display name | Your account and sign-in | Database |
| Password | Sign-in. Stored only as a salted scrypt hash, never in plain text | Database |
| Sessions | Keep you signed in. The cookie holds a random token; only its SHA-256 hash is stored, with the browser's user agent and IP address | Database |
| Optional two-step sign-in secret and recovery codes | Two-step sign-in. The secret is encrypted; recovery codes are stored as hashes | Database |
| Projects, requirements, analyses, plans, measurements and exports | The features you use | Database and file storage |
| Uploaded files (models, datasheets, logs) | Validation and analysis | File storage, inside your workspace |
| Terms acceptance (document, version, time, account id) | A record of what you agreed to | Database |
| Audit log (security-relevant actions, with IP address) and usage counts | Security, abuse prevention and your usage page | Database |
| Feedback you send: type, message, optional rating, optional name and email, the page you were on, and your account id if you were signed in | Reading and answering feedback and improving the service | Database |
| Optional contributions ("buy me a coffee"): Razorpay payment and order ids, amount, currency, status, time, and your account id if you were signed in | Recording that a contribution was paid, or refunded | Database |
| Requests from AI assistants connected to our MCP server: the values sent, such as the model, device and limits | Calculating the answer | Memory only. Recent answers are reused until newer ones replace them or the server restarts |
| Your IP address with a count of recent requests | Limiting overuse, for visitors with or without an account | Database, for a short time |

If you connect an AI assistant such as Claude or ChatGPT to our MCP server, it sends us only what it
puts in each request, not your whole conversation. No account is needed, and the requests are not
linked to one. The assistant can only read our built-in models and devices: it cannot see or change
accounts, projects or files. The IP address we see is often the assistant provider's, not yours. That
provider handles your conversation, and the answers we return, under its own privacy policy.

We do not sell your data, show advertising, or use your content to train models.

## 3. Who processes it for us

| Provider | What it does for us | What it receives |
|---|---|---|
| Google Cloud (Cloud Run, in the United States) | Runs the application | Everything the application handles while serving your requests |
| Neon | Hosts the database, including your uploaded files and exports | The database contents listed above |
| Razorpay (only if you choose to contribute) | Takes the optional ₹90 contribution | What you enter in Razorpay's own payment window (such as card, UPI or bank details, phone and email). That window is Razorpay's; those details do not reach our server |
| Brevo | Sends confirmation and password-reset email from {{contact}} | Your email address and the message |
| Sentry (only if turned on) | Reports server errors | Error type, route and request id; no request bodies, passwords or tokens |

These providers may process data outside your country. Uploaded documents are treated as data:
instructions written inside a file are never followed. The service does not use any third-party AI
or language-model service: your content, feedback and results are not sent to one. An
assistant that you connect yourself, as described in section 2, receives the answers it asks for. Razorpay
processes payment details under its own privacy policy.

## 4. Cookies and browser storage

One cookie keeps you signed in; it is necessary for the service and is not used for tracking. The
browser also remembers your chosen workspace, display mode and whether you closed the beta notice,
locally. There are no analytics or advertising cookies. If you open the contribution window,
Razorpay's own page runs in it and may set its own cookies.

## 5. How long data is kept

Your data is kept until you delete it or your workspace's retention rules remove it. An email address invited to a team workspace is kept until the invitation is answered or cancelled, or the workspace is deleted, and is sent one invitation email. The database
provider's restore history and encrypted backups may keep deleted data for up to 14 days. Security logs are kept while your account
exists. Request counts by IP address are cleared regularly, normally within a few days. Our hosting
provider also keeps technical request logs, which include IP addresses, for a limited time. Feedback is kept until it is no longer needed to improve the service, or until you ask us to
delete it. Contribution records are kept as long as the law requires for payment and tax records.
Deleting your account unlinks your feedback and contributions from it.

## 6. Your rights

- **Access and export:** each project has exports with a hashed manifest, and a workspace export.
- **Correct:** edit your name and projects at any time.
- **Delete:** Account → Delete account removes workspaces you own alone, with all their projects and
  files; in shared workspaces your name is removed from records.
- **Ask us:** for anything else, including a copy of your data or an objection, write to
  {{contact}}. Depending on where you live you may also complain to a data-protection authority.

## 7. Security

Passwords are hashed, sessions are HTTP-only cookies with CSRF protection, sign-in and password
reset are rate limited, two-step sign-in is available, connections use TLS, and every project, file
and export is checked against your workspace on the server. No system is perfectly secure.

## 8. Changes

When this policy changes materially, its version changes and you are asked to accept it at your
next sign-in.
