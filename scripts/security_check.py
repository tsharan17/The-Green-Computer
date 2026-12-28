"""Check the live site from outside: redirects, TLS, headers, link previews, exposure, reputation.

    python scripts/security_check.py                                # the production site
    python scripts/security_check.py --report DOMAIN_VERIFICATION.md
    python scripts/security_check.py --base https://www.example.com

Read only, standard library only: it sends GET, HEAD and one MCP "tools/list" request, signs in to
nothing and stores nothing on the server. Exit code 0 = no check failed. A service that gives no clear
answer is reported as INFO, never as a pass.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import http.client
import json
import re
import socket
import ssl
import struct
import sys
import time
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

TIMEOUT = 30
NOTES = "\n## Notes\n"
BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/140 Safari/537.36"
CRAWLERS = {"X": "Twitterbot/1.0", "Facebook": "facebookexternalhit/1.1", "LinkedIn": "LinkedInBot/1.0",
            "Google": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"}  # fmt: skip
SECRETS = {
    "Razorpay live key": r"rzp_live_[A-Za-z0-9]{8,}", "Google API key": r"AIza[0-9A-Za-z_-]{35}", "AWS key": r"AKIA[0-9A-Z]{16}",
    "Brevo key": r"xkeysib-[a-z0-9]{20,}", "GitHub token": r"gh[pousr]_[A-Za-z0-9]{36}", "API secret": r"\bsk-[A-Za-z0-9_-]{32,}",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY", "database address": r"postgres(?:ql)?(?:\+\w+)?://[^\s\"']+:[^\s\"']+@",
}  # fmt: skip


@dataclass
class Result:
    name: str
    status: str  # PASS, FAIL or INFO
    evidence: str
    severity: str
    fix: str = ""


@dataclass
class Reply:
    status: int
    headers: dict[str, str]
    body: bytes

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", "replace")


def fetch(url: str, method: str = "GET", headers: dict[str, str] | None = None, data: bytes | None = None) -> Reply:
    """One request, redirects not followed, so each hop can be checked."""
    u = urlsplit(url)
    make = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
    conn = make(u.netloc, timeout=TIMEOUT)
    try:
        conn.request(method, (u.path or "/") + (f"?{u.query}" if u.query else ""), body=data, headers={"User-Agent": BROWSER, **(headers or {})})
        r = conn.getresponse()
        return Reply(r.status, {k.lower(): v for k, v in r.getheaders()}, r.read())
    finally:
        conn.close()


def chain(url: str, limit: int = 6) -> list[tuple[int, str]]:
    hops = []
    for _ in range(limit):
        r = fetch(url)
        hops.append((r.status, url))
        if r.status not in (301, 302, 303, 307, 308):
            break
        url = urljoin(url, r.headers.get("location", ""))
    return hops


class Page(HTMLParser):
    def __init__(self, html: str) -> None:
        super().__init__()
        self.meta: dict[str, str] = {}
        self.canonical = self.title = ""
        self.resources: list[str] = []
        self._in_title = False
        self.feed(html)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: v or "" for k, v in attrs}
        if tag == "meta" and (a.get("property") or a.get("name")):
            self.meta.setdefault(a.get("property") or a["name"], a.get("content", ""))
        elif tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href", "")
        elif tag == "link" or (tag in ("script", "img", "iframe") and a.get("src")):
            self.resources.append(a.get("src") or a.get("href", ""))
        self._in_title = tag == "title"

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data

    def handle_endtag(self, tag: str) -> None:
        self._in_title = False


class Site:
    def __init__(self, base: str) -> None:
        self.base = base.rstrip("/")
        self.host = urlsplit(self.base).netloc
        self.bare = self.host.removeprefix("www.")
        self.home = fetch(self.base + "/")
        self.page = Page(self.home.text)
        self.assets = {u: fetch(u) for u in (urljoin(self.base + "/", r) for r in self.page.resources) if urlsplit(u).netloc == self.host and re.search(r"\.(js|css)$", u)}


def verdict(name: str, problems: list[str], evidence: str, severity: str, fix: str) -> Result:
    if problems:
        return Result(name, "FAIL", "; ".join(problems), severity, fix)
    return Result(name, "PASS", evidence, "None")


# --- the site itself ------------------------------------------------------------------------


def https_redirect(s: Site) -> Result:
    seen, bad = [], []
    for host in dict.fromkeys((s.bare, s.host)):
        r = fetch(f"http://{host}/")
        to = r.headers.get("location", "")
        seen.append(f"http://{host}/ -> {r.status} {to}")
        if r.status not in (301, 302, 307, 308) or not to.startswith("https://"):
            bad.append(seen[-1])
    return verdict("1. HTTP redirects to HTTPS", bad, "; ".join(seen), "High", "Redirect every http request to https.")


def www_redirect(s: Site) -> Result:
    name = "2. Non-www redirects to www"
    if s.bare == s.host:
        return Result(name, "INFO", f"{s.host} has no www form to redirect to", "None")
    r = fetch(f"https://{s.bare}/")
    to = r.headers.get("location", "")
    ok = r.status in (301, 308) and to == s.base + "/"
    line = f"https://{s.bare}/ -> {r.status} {to or '(no redirect)'}"
    return verdict(name, [] if ok else [line], line, "Low", "Release with GC_PUBLIC_URL set to the www address.")


def home_ok(s: Site) -> Result:
    line = f"{s.home.status} {s.home.headers.get('content-type')}, {len(s.home.body)} bytes"
    ok = s.home.status == 200 and "text/html" in s.home.headers.get("content-type", "")
    return verdict("3. Canonical homepage returns 200", [] if ok else [line], line, "High", "Check the service and its domain mapping.")


def tls(s: Site) -> Result:
    seen, bad = [], []
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    for host in dict.fromkeys((s.host, s.bare)):
        try:
            with socket.create_connection((host, 443), TIMEOUT) as raw, context.wrap_socket(raw, server_hostname=host) as c:
                days = int((ssl.cert_time_to_seconds(str(c.getpeercert()["notAfter"])) - time.time()) // 86400)
                seen.append(f"{host}: trusted, {c.version()}, {days} days left")
                if days < 14:
                    bad.append(f"{host}: certificate ends in {days} days")
        except (OSError, ssl.SSLError) as e:
            bad.append(f"{host}: {e}")
    return verdict("4. TLS certificate is valid", bad, "; ".join(seen), "High", "Renew or re-issue the certificate.")


def headers(s: Site) -> Result:
    h, bad = s.home.headers, []
    csp = h.get("content-security-policy", "")
    if int((re.search(r"max-age=(\d+)", h.get("strict-transport-security", "")) or [0, 0])[1]) < 15552000:
        bad.append("Strict-Transport-Security missing or under 180 days")
    if h.get("x-content-type-options") != "nosniff":
        bad.append("X-Content-Type-Options is not nosniff")
    for need in ("default-src 'self'", "object-src 'none'", "frame-ancestors 'none'"):
        if need not in csp:
            bad.append(f"Content-Security-Policy lacks {need}")
    if re.search(r"script-src[^;]*'unsafe-(inline|eval)'", csp):
        bad.append("Content-Security-Policy allows inline scripts or eval")
    bad += [f"{k} missing" for k in ("referrer-policy", "permissions-policy") if not h.get(k)]
    return verdict("5. Security headers", bad, "HSTS, CSP, nosniff, Referrer-Policy and Permissions-Policy are set", "Medium", "See SecurityHeaders in backend/app/security.py.")


def third_parties(s: Site) -> Result:
    hosts = sorted(set(re.findall(r"https://([^\s;]+)", s.home.headers.get("content-security-policy", ""))))
    loaded = sorted({urlsplit(r).netloc for r in s.page.resources if urlsplit(r).netloc not in ("", s.host)})
    bad = ([f"the policy allows {', '.join(hosts)}"] if hosts else []) + ([f"the page loads from {', '.join(loaded)}"] if loaded else [])
    return verdict("5b. No third party can load on the page", bad, "the policy names no other host and the page loads none", "Low",
                   "Expected only while Razorpay payments are switched on.")  # fmt: skip


def robots(s: Site) -> Result:
    r = fetch(s.base + "/robots.txt")
    bad = [] if r.status == 200 and "text/plain" in r.headers.get("content-type", "") else [f"{r.status} {r.headers.get('content-type')}"]
    if re.search(r"(?mi)^Disallow:\s*/\s*$", r.text):
        bad.append("it blocks the whole site")
    if f"Sitemap: {s.base}/sitemap.xml" not in r.text:
        bad.append("its Sitemap line does not use the canonical address")
    return verdict("6. robots.txt", bad, "200, allows crawlers, points to the canonical sitemap", "Low", "Edit frontend/public/robots.txt and release.")


def sitemap(s: Site) -> Result:
    r = fetch(s.base + "/sitemap.xml")
    locs = re.findall(r"<loc>([^<]+)</loc>", r.text)
    bad = [] if r.status == 200 and locs else [f"{r.status}, {len(locs)} addresses"]
    bad += [f"{u} is not a canonical address" for u in locs if not u.startswith(s.base + "/")]
    bad += [f"{u} answers {code}" for u in locs if (code := fetch(u).status) != 200]
    return verdict("7. sitemap.xml", bad, f"200, {len(locs)} canonical address(es), all answer 200", "Low", "Edit frontend/public/sitemap.xml and release.")


def _image(s: Site, url: str) -> list[str]:
    if not url.startswith(s.base + "/"):
        return [f"image address is {url or 'missing'}"]
    r = fetch(url)
    if r.status != 200 or not r.headers.get("content-type", "").startswith("image/"):
        return [f"image answers {r.status} {r.headers.get('content-type')}"]
    if r.body[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", r.body[16:24]) != (1200, 630):
        return ["image is not 1200x630"]
    return []


def open_graph(s: Site) -> Result:
    m = s.page.meta
    bad = [f"{k} missing" for k in ("og:type", "og:title", "og:description", "og:site_name") if not m.get(k)]
    if m.get("og:url") != s.base + "/":
        bad.append(f"og:url is {m.get('og:url')}")
    if s.page.canonical != s.base + "/":
        bad.append(f"canonical is {s.page.canonical}")
    if not s.page.title or not m.get("description"):
        bad.append("title or description missing")
    bad += _image(s, m.get("og:image", ""))
    return verdict("8. Open Graph, canonical, title", bad, f"complete; image 200, 1200x630; title: {s.page.title}", "Low", "Edit frontend/index.html and release.")


def twitter_card(s: Site) -> Result:
    m = s.page.meta
    bad = [f"{k} missing" for k in ("twitter:title", "twitter:description") if not m.get(k)]
    if m.get("twitter:card") != "summary_large_image":
        bad.append("twitter:card is not summary_large_image")
    bad += _image(s, m.get("twitter:image", ""))
    return verdict("9. X (Twitter) Card", bad, "summary_large_image with title, description and image", "Low", "Edit frontend/index.html and release.")


def redirects(s: Site) -> Result:
    seen, bad = [], []
    for start in dict.fromkeys((f"{s.base}/", f"https://{s.bare}/", f"http://{s.host}/", f"http://{s.bare}/")):
        hops = chain(start)
        seen.append(f"{start}: {len(hops) - 1}")
        away = [u for _, u in hops if urlsplit(u).netloc not in (s.host, s.bare)]
        if away or hops[-1][0] != 200 or len(hops) > 3:
            bad.append(" -> ".join(f"{c} {u}" for c, u in hops))
    return verdict("10. No unexpected redirects", bad, "redirects per address: " + ", ".join(seen) + "; none leaves the site", "High", "Remove the extra or foreign hop.")


def mixed(s: Site) -> Result:
    found = [r for r in s.page.resources if r.startswith("http://")]
    for u, a in s.assets.items():
        found += [f"{x} in {u.rsplit('/', 1)[-1]}" for x in re.findall(r"(?:url\(|src=|fetch\()[\"']?(http://[^\"')\s]+)", a.text)]
    return verdict("11. No mixed content", found, f"page and {len(s.assets)} script/style files load nothing over http", "Medium", "Use https addresses.")


def secrets(s: Site) -> Result:
    bad = [f"{what} in {u}" for u, a in {s.base + "/": s.home, **s.assets}.items() for what, rx in SECRETS.items() if re.search(rx, a.text)]
    for p in ("/.env", "/.git/config", "/Dockerfile", "/openapi.json", "/docs", "/backup.sql", "/green_computer.db", *(urlsplit(u).path + ".map" for u in s.assets)):
        if (code := fetch(s.base + p).status) == 200:
            bad.append(f"{p} answers {code}")
    return verdict("12. No exposed secrets or files", bad, f"{len(SECRETS)} key patterns and private file names checked, none found", "Critical", "Remove it and replace the key.")


def public_pages(s: Site) -> Result:
    want, bad = s.home.body, []
    for who, ua in CRAWLERS.items():
        r = fetch(s.base + "/", headers={"User-Agent": ua})
        if r.status != 200 or r.body != want:
            bad.append(f"{who}'s crawler gets a different answer ({r.status})")
    for p in ("/api/v1/health", "/api/v1/try/examples", "/api/v1/auth/legal/privacy", "/api/v1/auth/legal/terms"):
        if (code := fetch(s.base + p).status) != 200:
            bad.append(f"{p} answers {code}")
    return verdict("13. Public pages need no sign-in", bad, f"{', '.join(CRAWLERS)} crawlers get exactly what a browser gets; examples and policies are open", "Medium", "Make public pages answer everyone alike.")


def protected(s: Site) -> Result:
    paths = ("/api/v1/auth/me", "/api/v1/projects", "/api/v1/auth/tokens", "/api/v1/admin/feedback", "/api/v1/admin/contributions", "/metrics")
    got = {p: fetch(s.base + p).status for p in paths}
    bad = [f"{p} answers {c}" for p, c in got.items() if c not in (401, 403, 404)]
    return verdict("14. Private routes stay protected", bad, ", ".join(f"{p} {c}" for p, c in got.items()), "Critical", "Require a session on the route.")


def open_redirect(s: Site) -> Result:
    bad, evil = [], "evil.example"
    probes = [f"/?{k}=https://{evil}/" for k in ("next", "url", "redirect", "return_to", "continue")] + [f"//{evil}/", f"/%2F%2F{evil}/", f"/%5C{evil}/", f"/.{evil}/"]
    for base in dict.fromkeys((s.base, f"https://{s.bare}")):
        for p in probes:
            to = fetch(base + p).headers.get("location", "")
            if to and urlsplit(urljoin(base, to)).netloc != s.host:
                bad.append(f"{base}{p} -> {to}")
    return verdict("15. No open redirects", bad, f"{len(probes)} probes, none leaves the site", "High", "Build redirect targets from settings, never from the request.")


def mcp_works(s: Site) -> Result:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).encode()
    want = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    got = {h: fetch(f"https://{h}/mcp", "POST", want, body).status for h in dict.fromkeys((s.bare, s.host))}
    bad = [f"https://{h}/mcp answers {c}" for h, c in got.items() if c != 200]
    return verdict("16. AI assistants reach /mcp on both addresses", bad, ", ".join(f"{h} {c}" for h, c in got.items()), "High", "Never redirect /mcp: published listings use the address without www.")


def security_txt(s: Site) -> Result:
    r = fetch(s.base + "/.well-known/security.txt")
    ok = r.status == 200 and "Contact:" in r.text and "Expires:" in r.text
    return verdict("17. Security contact (security.txt)", [] if ok else [f"answers {r.status}"], "200 with Contact and Expires", "Low", "Set GC_CONTACT_EMAIL and release.")


# --- what others say about the domain ---------------------------------------------------------


def _json(url: str) -> dict:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": BROWSER, "Accept": "application/dns-json"}), timeout=TIMEOUT) as r:
        return json.load(r)


def domain_age(s: Site) -> Result:
    d = _json(f"https://rdap.org/domain/{s.bare}")
    made = next(e["eventDate"] for e in d["events"] if e["eventAction"] == "registration")
    days = (datetime.now(UTC) - datetime.fromisoformat(made.replace("Z", "+00:00"))).days
    line = f"registered {made[:10]}, {days} days ago"
    if days < 90:
        return Result("R1. Domain age", "INFO", line + "; many filters distrust domains under about 30 to 90 days old", "Medium", "Only time fixes this.")
    return Result("R1. Domain age", "PASS", line, "None")


def dns_filters(s: Site) -> Result:
    """Security resolvers refuse a blocked name or answer 0.0.0.0."""
    a = _json(f"https://security.cloudflare-dns.com/dns-query?name={s.bare}&type=A")
    answers = [x["data"] for x in a.get("Answer", [])]
    ok = bool(answers) and "0.0.0.0" not in answers
    return verdict("R2. Cloudflare malware filter", [] if ok else ["blocked or no answer"], "not blocked", "High", "Ask Cloudflare Radar for a review.")


def threat_history(s: Site) -> Result:
    d = _json(f"https://otx.alienvault.com/api/v1/indicators/domain/{s.bare}/general")
    pulses = d.get("pulse_info", {}).get("pulses", [])
    if not pulses:
        return Result("R3. Public threat lists (AlienVault OTX)", "PASS", "in none", "None")
    names = "; ".join(sorted({f"{p['name']} (list created {p['created'][:10]})" for p in pulses}))
    return Result("R3. Public threat lists (AlienVault OTX)", "FAIL", names, "High", "Ask otx-support@alienvault.com to review them, giving the date you registered the domain.")


def vendor_verdicts(s: Site) -> Result:
    return Result("R4. Security vendor verdicts", "INFO", f"check by hand: https://www.virustotal.com/gui/domain/{s.bare}", "High",
                  "Ask each vendor that flags the domain for a review; see SECURITY_AUDIT.md.")  # fmt: skip


CHECKS: tuple[Callable[[Site], Result], ...] = (
    https_redirect, www_redirect, home_ok, tls, headers, third_parties, robots, sitemap, open_graph, twitter_card, redirects, mixed,
    secrets, public_pages, protected, open_redirect, mcp_works, security_txt, domain_age, dns_filters, threat_history, vendor_verdicts,
)  # fmt: skip


def run(check: Callable[[Site], Result], s: Site) -> Result:
    try:
        return check(s)
    except Exception as e:  # noqa: BLE001 - one broken check must not hide the others
        outside = check in (domain_age, dns_filters, threat_history)
        what = f"no answer: {type(e).__name__}: {e}"
        return Result(check.__name__, "INFO" if outside else "FAIL", what, "Unknown", "Run the check again.")


def table(results: list[Result]) -> str:
    def cell(t: str) -> str:
        return t.replace("|", "\\|").replace("\n", " ")

    rows = [f"| {cell(r.name)} | **{r.status}** | {cell(r.evidence)} | {r.severity} | {cell(r.fix) or 'None needed'} |" for r in results]
    return "\n".join(["| Test | Result | Evidence | Severity | What to do |", "|---|---|---|---|---|", *rows])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="https://www.thegreencomputer.com", help="the canonical address")
    ap.add_argument("--report", help="also write the results as Markdown to this file")
    args = ap.parse_args()
    site = Site(args.base)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        results = list(pool.map(lambda c: run(c, site), CHECKS))
    for r in results:
        print(f"{r.status:<4}  {r.name}\n      {r.evidence}" + (f"\n      -> {r.fix}" if r.status != "PASS" and r.fix else ""))
    count = {k: sum(r.status == k for r in results) for k in ("PASS", "FAIL", "INFO")}
    summary = f"{count['PASS']} passed, {count['FAIL']} failed, {count['INFO']} for information"
    print("\n" + summary)
    if args.report:
        when = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
        path = Path(args.report)
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        notes = old[old.index(NOTES):] if NOTES in old else ""  # written by hand, kept
        head = f"# Domain verification\n\nChecked {site.base} on {when}: **{summary}**.\n"
        how = f"Made by `python scripts/security_check.py --report {path.name}`, which replaces everything above \"Notes\".\n"
        path.write_text(f"{head}{how}\n{table(results)}\n{notes}", encoding="utf-8", newline="\n")
    return 1 if count["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
