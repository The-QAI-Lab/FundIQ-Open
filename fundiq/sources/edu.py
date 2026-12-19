"""School (.edu / .ac.xx) funding discovery.

Give FundIQ a student or researcher email and it finds scholarships, fellowships and internal grants published
on *that school's own website*. Only the domain is used — the email address is never sent anywhere.

How it works (polite and bounded):
  1. Probe a short list of well-known funding paths on the school's domain.
  2. Optionally add pages found by a web-search API if you set BRAVE_SEARCH_API_KEY (site:school.edu queries).
  3. Follow on-site links whose URL/text mention scholarships, fellowships, grants, funding, awards (depth 1).
  4. Turn each relevant page into an Opportunity (title, summary, eligibility sentences, deadline, career stage).

Safety: only the derived domain and its subdomains are fetched; private/loopback addresses are refused;
robots.txt is honoured; pages are size-capped; requests are rate-limited and identify themselves.
Results are pointers, always flagged "verify at source".
"""
from __future__ import annotations

import ipaddress
import re
import socket
import time
from datetime import date
from urllib import robotparser
from urllib.parse import urlparse

import httpx

from ..schemas import Opportunity
from . import htmlutil

UA = "FundIQ-Open/0.1 (+https://github.com/The-QAI-Lab/FundIQ-Open; funding-discovery; respects robots.txt)"
SEED_PATHS = [
    "/scholarships", "/financial-aid/scholarships", "/financialaid/scholarships", "/admissions/scholarships",
    "/fellowships", "/graduate/funding", "/graduate/fellowships", "/grad/funding", "/gradschool/funding",
    "/research/funding", "/research/funding-opportunities", "/research/internal-funding", "/ura/funding",
    "/undergraduate-research/funding", "/honors/scholarships", "/grants", "/awards", "/sponsored-programs/funding",
]
# Subdomains schools commonly use for funding offices: probed at their root and a couple of paths.
SEED_HOSTS = ["scholarships", "financialaid", "finaid", "gradschool", "graduate", "grad", "research", "ugresearch", "honors"]
SEED_HOST_PATHS = ["/", "/scholarships", "/funding", "/fellowships"]
NEWS_PARTS = ("/news", "/posts/", "/blog", "/stories", "/events", "/calendar", "/press")
QUALIFY = ("scholarship", "fellowship", "grant", "funding", "award", "stipend", "assistantship")
NOISE = re.compile(r"tuition|bursar|calculator|compliance|polic(?:y|ies)|security|integrity|all-stories|/stories|today\.|news\.|"
                   r"scholarship (?:at|in)\b|and scholarship|research (?:and|&) scholarship|cost-of|cost and", re.IGNORECASE)
KEYWORDS = ("scholarship", "fellowship", "grant", "funding", "award", "stipend", "bursar", "financial-aid", "financial aid")
_PUBLIC_SUFFIX = {"ac", "edu", "co", "com", "gov", "org"}
_DATE = re.compile(
    r"(?:deadline|due|closes?|apply by|submission)[^.\n]{0,40}?"
    r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4})", re.IGNORECASE)
_MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


# ---- domain handling ------------------------------------------------------

def school_domain(email_or_host: str) -> str:
    """'ada@cs.unc.edu' -> 'unc.edu';  'x@student.ox.ac.uk' -> 'ox.ac.uk';  non-academic -> ''."""
    host = (email_or_host.rsplit("@", 1)[-1]).strip().lower().strip(".")
    if not re.fullmatch(r"[a-z0-9.-]{3,253}", host) or "." not in host:
        return ""
    parts = host.split(".")
    if parts[-1] == "edu":
        return ".".join(parts[-2:]) if len(parts) >= 2 else ""
    if len(parts) >= 3 and parts[-2] in ("edu", "ac") and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    return ""


def _is_public_host(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    except OSError:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False
    return bool(infos)


def _on_domain(url: str, domain: str) -> bool:
    h = (urlparse(url).hostname or "").lower()
    return urlparse(url).scheme in ("http", "https") and (h == domain or h.endswith("." + domain))


# ---- fetching -------------------------------------------------------------

class Fetcher:
    def __init__(self, domain: str, client: httpx.Client | None = None, check_dns: bool = True, delay: float = 0.4, max_pages: int = 25):
        self.domain, self.check_dns, self.delay, self.max_pages = domain, check_dns, delay, max_pages
        self.client = client or httpx.Client(timeout=12.0, headers={"User-Agent": UA}, follow_redirects=False)
        self._robots: dict[str, robotparser.RobotFileParser | None] = {}
        self._last = 0.0
        self.fetched = 0  # successful HTML pages
        self.requests = 0  # all HTTP requests (hard-capped)
        self.errors: list[str] = []

    def _allowed(self, url: str) -> bool:
        host = urlparse(url).netloc
        if host not in self._robots:
            rp = robotparser.RobotFileParser()
            try:
                r = self.client.get(f"https://{host}/robots.txt")
                rp.parse(r.text.splitlines() if r.status_code == 200 else [])
                self._robots[host] = rp
            except httpx.HTTPError:
                self._robots[host] = None
        rp = self._robots[host]
        return True if rp is None else rp.can_fetch(UA, url)

    def get(self, url: str, hops: int = 3) -> tuple[str, str] | None:
        """Return (final_url, html) or None. Never leaves the school's domain."""
        if self.requests >= 220:
            return None
        for _ in range(hops + 1):
            if not _on_domain(url, self.domain):
                return None
            if self.check_dns and not _is_public_host(urlparse(url).hostname or ""):
                return None
            if not self._allowed(url):
                return None
            wait = self.delay - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                r = self.client.get(url)
            except httpx.HTTPError as exc:
                self.errors.append(f"{urlparse(url).path or '/'}: {str(exc)[:80]}")
                return None
            self.requests += 1
            if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                url = str(httpx.URL(url).join(r.headers["location"]))
                continue
            if r.status_code != 200 or "html" not in r.headers.get("content-type", "").lower():
                return None
            self.fetched += 1
            return url, r.text[:1_000_000]
        return None


# ---- extraction -----------------------------------------------------------

def _kind(text: str) -> str:
    t = text.lower()
    counts = {"scholarship": t.count("scholarship"), "fellowship": t.count("fellowship") + t.count("assistantship"),
              "grant": t.count("grant") + t.count("funding")}
    best = max(counts, key=counts.get)
    return best if counts[best] else "other"


def _stages(text: str) -> list[str]:
    t = text.lower()
    out = []
    if "undergrad" in t:
        out.append("undergraduate")
    if re.search(r"\bmaster|graduate student|graduate-level", t):
        out.append("masters")
    if re.search(r"doctoral|\bph\.?d", t):
        out.append("phd")
    if "postdoc" in t:
        out.append("postdoc")
    if re.search(r"faculty|principal investigator", t):
        out.append("early_faculty")
    return list(dict.fromkeys(out))


def _deadline(text: str) -> str | None:
    today = date.today()
    for m in _DATE.finditer(text):
        raw = re.sub(r"(st|nd|rd|th),", ",", m.group(1).replace(".", ""), flags=re.IGNORECASE)
        mon = _MONTHS.get(raw[:3].lower())
        nums = re.findall(r"\d+", raw)
        if mon and len(nums) >= 2:
            try:
                d = date(int(nums[-1]), mon, int(nums[0]))
            except ValueError:
                continue
            if d >= today:
                return d.isoformat()
    return None


def _eligibility(text: str) -> str:
    sents = re.split(r"(?<=[.!?])\s+", text)
    hits = [s for s in sents if re.search(r"\beligible|must be|open to|enrolled|applicants? (?:must|should)|requirements?\b", s, re.IGNORECASE)]
    return " ".join(hits[:4])[:700]


def page_to_opportunity(url: str, html: str, domain: str, school: str = "") -> Opportunity | None:
    pg = htmlutil.parse(html, url)
    title = (pg["h1"] or pg["title"]).strip()
    title = re.sub(r"\s*[|\-–—]\s*[^|\-–—]{0,60}$", "", title) if len(title) > 70 else title
    blob = f"{title} {url}".lower()
    if any(n in urlparse(url).path.lower() + "/" for n in NEWS_PARTS):
        return None  # news/blog/event posts talk *about* funding but are not programs
    if not title or not any(k in blob for k in QUALIFY) or NOISE.search(blob) or len(pg["text"]) < 250:
        return None
    text = pg["text"][:6000]
    summary = (pg["meta"] or text[:400]).strip()
    return Opportunity(
        kind=_kind(f"{title} {text}"), title=title[:200], funder=school or domain, summary=summary[:500],
        description=text[:4000], eligibility=_eligibility(text), career_stages=_stages(f"{title} {text[:2500]}"),
        deadline=_deadline(text), url=url, source=f"edu:{domain}", verify=True, school_domain=domain,
        country_scope=[], fields=[])


# ---- discovery ------------------------------------------------------------

def _search_urls(domain: str, api_key: str, client: httpx.Client) -> list[str]:
    urls: list[str] = []
    for q in ("scholarships", "fellowships", "research funding grants"):
        try:
            r = client.get("https://api.search.brave.com/res/v1/web/search", params={"q": f"site:{domain} {q}", "count": 10},
                           headers={"X-Subscription-Token": api_key, "Accept": "application/json"})
            if r.status_code == 200:
                urls += [x.get("url", "") for x in (r.json().get("web") or {}).get("results", [])]
        except httpx.HTTPError:
            continue
    return [u for u in urls if _on_domain(u, domain)]


def discover(domain: str, brave_key: str = "", client: httpx.Client | None = None, check_dns: bool = True,
             delay: float = 0.4, max_pages: int = 25, extra_urls: list[str] | None = None) -> tuple[list[Opportunity], dict]:
    domain = school_domain(domain) or ""
    extra_urls = [u for u in (extra_urls or []) if _on_domain(u, domain)] if domain else []
    if not domain:
        return [], {"error": "Not an academic domain"}
    f = Fetcher(domain, client, check_dns, delay, max_pages)
    queue: list[str] = [f"https://www.{domain}{p}" for p in SEED_PATHS] + [f"https://www.{domain}/", f"https://{domain}/"]
    for sub in SEED_HOSTS:
        queue += [f"https://{sub}.{domain}{p}" for p in SEED_HOST_PATHS]
    if brave_key:
        queue = _search_urls(domain, brave_key, f.client) + queue
    queue = [*extra_urls, *queue]
    seen: set[str] = set()
    found: dict[str, Opportunity] = {}
    school = ""
    depth1: list[str] = []

    def visit(url: str) -> None:
        nonlocal school
        got = f.get(url)
        if not got:
            return
        final, html = got
        pg = htmlutil.parse(html, final)
        school = school or re.split(r"\s+[|\-–—]\s+", pg["title"])[-1][:80]
        o = page_to_opportunity(final, html, domain, school)
        if o:
            found[final] = o
        for href, anchor in pg["links"]:
            if _on_domain(href, domain) and any(k in f"{href} {anchor}".lower() for k in KEYWORDS) \
                    and not re.search(r"\.(pdf|docx?|xlsx?|zip|jpg|png)$", href, re.IGNORECASE):
                depth1.append(href)

    for url in queue:  # probes are cheap (most 404), so cap *successful* fetches, not guesses
        if url not in seen and len(seen) < 150 and f.fetched < max_pages:
            seen.add(url)
            visit(url)
    for url in dict.fromkeys(depth1):
        if url not in seen and f.fetched < max_pages * 2:
            seen.add(url)
            visit(url)
    return list(found.values()), {"domain": domain, "pages_fetched": f.fetched, "requests": f.requests, "found": len(found), "errors": f.errors[:3],
                                  "search_api": bool(brave_key)}
