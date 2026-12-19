"""Tiny dependency-free HTML helpers (stdlib html.parser)."""
from __future__ import annotations

import contextlib
import re
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin

_SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form", "aside"}


class _Page(HTMLParser):
    def __init__(self, base: str):
        super().__init__(convert_charrefs=True)
        self.base, self.title, self.h1, self.meta = base, "", "", ""
        self.text: list[str] = []
        self.links: list[tuple[str, str]] = []
        self._skip = 0
        self._tag = ""
        self._href: str | None = None
        self._anchor: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in _SKIP:
            self._skip += 1
        self._tag = tag
        if tag == "meta" and (a.get("name") or "").lower() in ("description", "og:description") or a.get("property") == "og:description":
            self.meta = self.meta or (a.get("content") or "").strip()
        if tag == "a" and a.get("href"):
            self._href, self._anchor = urldefrag(urljoin(self.base, a["href"]))[0], []

    def handle_endtag(self, tag):
        if tag in _SKIP and self._skip:
            self._skip -= 1
        if tag == "a" and self._href:
            self.links.append((self._href, " ".join(self._anchor).strip()))
            self._href = None
        self._tag = ""

    def handle_data(self, data):
        d = data.strip()
        if not d:
            return
        if self._tag == "title" and not self.title:
            self.title = d
        if self._href is not None:
            self._anchor.append(d)
        if self._skip:
            return
        if self._tag == "h1" and not self.h1:
            self.h1 = d
        self.text.append(d)


def parse(html: str, base_url: str) -> dict:
    p = _Page(base_url)
    with contextlib.suppress(Exception):  # malformed HTML must never break a crawl
        p.feed(html[:1_000_000])
    text = re.sub(r"\s+", " ", " ".join(p.text)).strip()
    return {"title": p.title.strip(), "h1": p.h1.strip(), "meta": p.meta, "text": text, "links": p.links}
