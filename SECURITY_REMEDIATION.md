# Security remediation (2026-12-28)

What was changed after [SECURITY_AUDIT.md](SECURITY_AUDIT.md), and what only other people can fix.
**Not released yet.** No secret, database or existing feature was changed.

## Changes

| Change | Where |
|---|---|
| Pages on the bare domain go to `https://www.thegreencomputer.com` (301). The target comes from `GC_PUBLIC_URL`, never from the request. `/mcp`, `/api/` and `/.well-known/` are left alone, because published AI-app listings use the bare address | `backend/app/security.py`, `main.py` |
| Razorpay is allowed by the security policy only when its keys are set | `backend/app/security.py` |
| `/.well-known/security.txt`, from `GC_CONTACT_EMAIL` | `backend/app/main.py` |
| Canonical, Open Graph, X Card, robots.txt and sitemap use www | `frontend/index.html`, `frontend/public/` |
| About page: who runs it, contact, security reports, account deletion; linked in every footer | `frontend/src/pages/AboutPage.tsx`, `App.tsx`, `LegalPage.tsx`, `landingCopy.ts`, `landingStatic.ts` |
| Both addresses are accepted as origins | `deploy/cloudrun/env.yaml` |
| Vite 6.4.5 to 6.4.6 | `frontend/package.json`, lock file |
| Live check of the 15 requested points and more | `scripts/security_check.py` |
| Tests | `backend/tests/test_canonical_host.py`, `test_public_beta.py`, `frontend/e2e/`, `scripts/e2e_server.py` |

The existing titles and descriptions were kept: they were already complete, and they use the product's real
name, "The Green Computer".

## Test results

| Suite | Result |
|---|---|
| Backend | 413 passed, 2 skipped (they need a PostgreSQL server). One header test expected the old Razorpay policy; it was updated and its file passes |
| Frontend unit | 7 passed |
| Browser and accessibility | 25 passed. Two timed out while three groups ran at once; both passed when rerun alone |
| Lint, types, build | pass |
| Local rehearsal of the live check | 17 of 17 passed |
| Returning visitor with the saved offline app | redirected correctly |

## Release

```
deploy/cloudrun/deploy.ps1 -Project <project> -PublicUrl https://www.thegreencomputer.com
python scripts/security_check.py --report DOMAIN_VERIFICATION.md
```

- People signed in on the bare address must sign in once more: the session cookie belongs to one address.
- To undo the redirect, deploy again with `-PublicUrl https://thegreencomputer.com`. Browsers remember it for
  at most an hour.

## What only others can fix

Release first, so that reviewers see the finished site. Then:

1. **Ask each vendor for a review.** Contacts are from VirusTotal's list of false-positive contacts.

   | Vendor | Where |
   |---|---|
   | Fortinet | https://www.fortiguard.com/faq/wfratingsubmit |
   | Kaspersky | https://opentip.kaspersky.com or newvirus@kaspersky.com |
   | Sophos | https://support.sophos.com or samples@sophos.com |
   | BitDefender | virus_submission@bitdefender.com |
   | G-Data | https://www.gdata.de/help/en/general/GeneralInformation/submitFileAppURL/ |
   | alphaMountain | https://www.alphamountain.ai/false-positive/ or support@alphamountain.ai |
   | CyRadar | virustotal@cyradar.com |
   | Lionic | https://www.lionic.com/supports/report-false-positive/ |
   | AlienVault OTX | no working address: otx-support@alienvault.com bounced on 2026-12-28; needs an OTX account |

2. **Reanalyse on VirusTotal** after the replies: https://www.virustotal.com/gui/domain/thegreencomputer.com
3. **Ask X for a review**: https://help.x.com/forms/spam, "I'm not able to share a link in a Post".
4. Do not repost the link, shorten it or route it through another domain in the meantime. X can suspend
   accounts that try to get around a block.

There is no promised time for any of these reviews, and X may keep the block.
