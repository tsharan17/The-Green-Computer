# Domain verification

Checked https://www.thegreencomputer.com on 2026-12-28 15:50 UTC: **12 passed, 8 failed, 2 for information**.
Made by `python scripts/security_check.py --report DOMAIN_VERIFICATION.md`, which replaces everything above "Notes".

| Test | Result | Evidence | Severity | What to do |
|---|---|---|---|---|
| 1. HTTP redirects to HTTPS | **PASS** | http://thegreencomputer.com/ -> 302 https://thegreencomputer.com/; http://www.thegreencomputer.com/ -> 302 https://www.thegreencomputer.com/ | None | None needed |
| 2. Non-www redirects to www | **FAIL** | https://thegreencomputer.com/ -> 200 (no redirect) | Low | Release with GC_PUBLIC_URL set to the www address. |
| 3. Canonical homepage returns 200 | **PASS** | 200 text/html; charset=utf-8, 8954 bytes | None | None needed |
| 4. TLS certificate is valid | **PASS** | www.thegreencomputer.com: trusted, TLSv1.3, 86 days left; thegreencomputer.com: trusted, TLSv1.3, 86 days left | None | None needed |
| 5. Security headers | **PASS** | HSTS, CSP, nosniff, Referrer-Policy and Permissions-Policy are set | None | None needed |
| 5b. No third party can load on the page | **FAIL** | the policy allows *.razorpay.com, api.razorpay.com, checkout.razorpay.com | Low | Expected only while Razorpay payments are switched on. |
| 6. robots.txt | **FAIL** | its Sitemap line does not use the canonical address | Low | Edit frontend/public/robots.txt and release. |
| 7. sitemap.xml | **FAIL** | https://thegreencomputer.com/ is not a canonical address | Low | Edit frontend/public/sitemap.xml and release. |
| 8. Open Graph, canonical, title | **FAIL** | og:url is https://thegreencomputer.com/; canonical is https://thegreencomputer.com/; image address is https://thegreencomputer.com/og-image.png | Low | Edit frontend/index.html and release. |
| 9. X (Twitter) Card | **FAIL** | image address is https://thegreencomputer.com/og-image.png | Low | Edit frontend/index.html and release. |
| 10. No unexpected redirects | **PASS** | redirects per address: https://www.thegreencomputer.com/: 0, https://thegreencomputer.com/: 0, http://www.thegreencomputer.com/: 1, http://thegreencomputer.com/: 1; none leaves the site | None | None needed |
| 11. No mixed content | **PASS** | page and 2 script/style files load nothing over http | None | None needed |
| 12. No exposed secrets or files | **PASS** | 8 key patterns and private file names checked, none found | None | None needed |
| 13. Public pages need no sign-in | **PASS** | X, Facebook, LinkedIn, Google crawlers get exactly what a browser gets; examples and policies are open | None | None needed |
| 14. Private routes stay protected | **PASS** | /api/v1/auth/me 401, /api/v1/projects 401, /api/v1/auth/tokens 404, /api/v1/admin/feedback 401, /api/v1/admin/contributions 401, /metrics 404 | None | None needed |
| 15. No open redirects | **PASS** | 9 probes, none leaves the site | None | None needed |
| 16. AI assistants reach /mcp on both addresses | **PASS** | thegreencomputer.com 200, www.thegreencomputer.com 200 | None | None needed |
| 17. Security contact (security.txt) | **FAIL** | answers 404 | Low | Set GC_CONTACT_EMAIL and release. |
| R1. Domain age | **INFO** | registered 2026-12-24, 3 days ago; many filters distrust domains under about 30 to 90 days old | Medium | Only time fixes this. |
| R2. Cloudflare malware filter | **PASS** | not blocked | None | None needed |
| R3. Public threat lists (AlienVault OTX) | **FAIL** | CERT.PL list of malicious domains (list created 2023-10-29); DGA by Cybsec (list created 2023-11-22); Phishing Army Blocklist Extended (list created 2024-12-25) | High | Ask otx-support@alienvault.com to review them, giving the date you registered the domain. |
| R4. Security vendor verdicts | **INFO** | check by hand: https://www.virustotal.com/gui/domain/thegreencomputer.com | High | Ask each vendor that flags the domain for a review; see SECURITY_AUDIT.md. |

## Notes

**This table shows the live site before the release of the changes in
[SECURITY_REMEDIATION.md](SECURITY_REMEDIATION.md).** Checks 2, 5b, 6, 7, 8, 9 and 17 fail because the
fixes are not live yet. On 2026-12-28 the same 17 site checks (all but TLS and the outside services) were run
against the new build on a local server answering as both addresses: all passed. R3 is an outside list and
does not change with a release. Run the script again after the release.

### Redirects after the release

| Asked for | Steps | Ends at |
|---|---|---|
| `https://www.thegreencomputer.com/` | 0 | itself, 200 |
| `https://thegreencomputer.com/` | 1 (301) | the www address |
| `http://www.thegreencomputer.com/` | 1 (302, by Google) | the www address |
| `http://thegreencomputer.com/` | 2 (302 by Google, then 301) | the www address |

The last case takes two steps because Google's front end changes http to https before the app sees the
request, and Cloud Run domain mapping has no setting for it. `/mcp`, `/api/` and `/.well-known/` answer on
both addresses on purpose.

### DNS and certificates (2026-12-28)

Both names point to Google. Each has its own Google Trust Services certificate, valid until 2027-03-24 and
renewed by Google. Mail records say that the domain sends and receives no mail (null MX, SPF `-all`, DMARC
`reject`), so nobody can pass as it by email. DNSSEC and CAA are not set; both are optional hardening.

### Reputation (2026-12-28)

| Source | thegreencomputer.com | www.thegreencomputer.com |
|---|---|---|
| VirusTotal | **8 of 92 say phishing**: alphaMountain.ai, BitDefender, CyRadar, Fortinet, G-Data, Kaspersky, Lionic, Sophos | 0 of 92 |
| AlienVault OTX | **in 4 lists**, three dating from 2023 and one from 2024 | none |
| Google Safe Browsing | nothing unsafe reported | not checked separately |
| Spamhaus DBL, SURBL | not listed | not checked separately |
| CERT Polska and Phishing Army, current lists | not listed any more | not listed |
| OpenPhish, URLhaus, StevenBlack | not listed | not listed |
| Cloudflare, Quad9, OpenDNS, AdGuard, CleanBrowsing | not blocked | not checked separately |
| Sucuri SiteCheck | no malware | not checked separately |

A clean result for the www name does not get around X's block, and it should not be used to try: filters
usually judge the registered domain, and X warns against evading a block.

No clear answer was available from URIBL, Barracuda, crt.sh and the Internet Archive.
