"""Profile documents: personal statements, essays, recommendation letters, CVs and links to preprints / journal articles.

Everything stays in your local SQLite file. Text is extracted on this machine and used only to improve matching and the
"what you're missing" checklist; it is never sent anywhere. (Thoth only sees a document if you paste it into a chat.)

How documents help
  * Statements, essays, CV text and publication titles/abstracts add evidence terms to the fit score (blended in at a low
    weight so your stated interests still lead).
  * An uploaded personal statement, CV, transcript, letter… counts as "you have it" in the readiness checklist, so you
    don't have to tick the box yourself. Letters are counted ("1 of 3").
  * Preprint / journal links count toward "publications".
  * Recommendation-letter text is never read for matching (it is written about you, and is usually confidential).
"""
from __future__ import annotations

import io
import json
import re
import zipfile
from typing import Any
from urllib.parse import quote, urlparse

import httpx

from . import db

MAX_BYTES = 10 * 1024 * 1024          # per uploaded file
MAX_PER_OWNER = 60
TEXT_CAP = 100_000                    # characters kept per document
USE_PER_DOC = 3_000                   # characters of one document used for matching
USE_TOTAL = 9_000
ALLOWED_EXT = {".pdf", ".docx", ".txt", ".md"}

# kind -> (label, readiness material key it satisfies, text used for matching?)
RESEARCHER_KINDS: dict[str, tuple[str, str | None, bool]] = {
    "personal_statement": ("Personal statement", "personal_statement", True),
    "essay": ("Essay", "personal_statement", True),
    "research_statement": ("Research statement / plan", "research_statement", True),
    "recommendation_letter": ("Recommendation letter", "recommendation_letters", False),
    "cv": ("CV / résumé", "cv", True),
    "transcript": ("Transcript", "transcripts", False),
    "writing_sample": ("Writing sample", "writing_sample", True),
    "portfolio": ("Portfolio", "portfolio", True),
    "proposal_draft": ("Proposal draft", "proposal_draft", True),
    "test_scores": ("Test scores", "test_scores", False),
    "preprint": ("Preprint", "publication", True),
    "journal_article": ("Journal article", "publication", True),
    "other": ("Other", None, False),
}
LAB_KINDS: dict[str, tuple[str, str | None, bool]] = {
    "research_statement": ("Lab research statement", None, True),
    "preliminary_data": ("Preliminary data", "preliminary_data", False),
    "budget": ("Budget", "budget", False),
    "data_management_plan": ("Data management plan", "data_management_plan", True),
    "letters_of_support": ("Letter of support", "letters_of_support", False),
    "irb_approval": ("IRB approval", "irb_approval", False),
    "institutional_signoff": ("Institutional sign-off", "institutional_signoff", False),
    "cost_share": ("Cost-share commitment", "cost_share", False),
    "sam_registration": ("SAM.gov / UEI registration", "sam_registration", False),
    "preprint": ("Preprint", "publication", True),
    "journal_article": ("Journal article", "publication", True),
    "other": ("Other", None, False),
}
LINK_KINDS = {"preprint", "journal_article"}


class DocError(ValueError):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def kinds_for(owner: str) -> dict[str, tuple[str, str | None, bool]]:
    return LAB_KINDS if owner == "lab" else RESEARCHER_KINDS


def kind_list(owner: str) -> list[dict]:
    return [{"key": k, "label": v[0], "link": k in LINK_KINDS} for k, v in kinds_for(owner).items()]


# ---- text extraction (local, no network) ----------------------------------

def _clean(t: str) -> str:
    t = t.replace("\x00", " ")
    t = re.sub(r"[ \t\u00a0]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()[:TEXT_CAP]


def _docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        info = z.getinfo("word/document.xml")
        if info.file_size > 25 * 1024 * 1024:
            raise DocError("That .docx is too large to read.")
        xml = z.read("word/document.xml").decode("utf-8", "replace")
    xml = re.sub(r"</w:p>|<w:br\s*/>|<w:tab\s*/>", "\n", xml)
    xml = re.sub(r"<[^>]+>", "", xml)
    return (xml.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
               .replace("&apos;", "'"))


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader  # imported lazily so a broken install never blocks the rest of the app

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        return ""
    out: list[str] = []
    for page in reader.pages[:80]:
        out.append(page.extract_text() or "")
        if sum(map(len, out)) > TEXT_CAP:
            break
    return "\n".join(out)


def extract_text(filename: str, data: bytes) -> tuple[str, str]:
    """Return (text, note). Never raises for unreadable content; a note explains what happened."""
    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
    if ext not in ALLOWED_EXT:
        raise DocError("Unsupported file type. Upload a PDF, DOCX, TXT or MD file (or paste the text).", 415)
    try:
        if ext in (".txt", ".md"):
            return _clean(data.decode("utf-8", "replace")), ""
        if ext == ".docx":
            if not data.startswith(b"PK"):
                raise DocError("That doesn't look like a valid .docx file.")
            return _clean(_docx_text(data)), ""
        if not data.startswith(b"%PDF"):
            raise DocError("That doesn't look like a valid PDF.")
        text = _clean(_pdf_text(data))
        if not text:
            return "", "No text found in this PDF (it may be a scan or password-protected). It is stored, but can't improve matching."
        return text, ""
    except DocError:
        raise
    except Exception:  # noqa: BLE001 - any parser failure on a corrupt/exotic file just means "no text"; the file is still kept
        return "", "Could not read text from this file. It is stored, but can't improve matching."


# ---- storage --------------------------------------------------------------

def _owner_ok(owner: str) -> None:
    if owner == "lab":
        return
    m = re.fullmatch(r"r:(\d+)", owner or "")
    if not m or not db.connect().execute("SELECT 1 FROM researchers WHERE id=?", (int(m.group(1)),)).fetchone():
        raise DocError("Unknown profile.", 404)


def _check(owner: str, kind: str, title: str) -> str:
    _owner_ok(owner)
    if kind not in kinds_for(owner):
        raise DocError("Unknown document type.")
    count = db.connect().execute("SELECT COUNT(*) FROM documents WHERE owner=?", (owner,)).fetchone()[0]
    if count >= MAX_PER_OWNER:
        raise DocError(f"Limit of {MAX_PER_OWNER} documents per profile reached.", 409)
    return (title or "").strip()[:200]


def _insert(owner: str, kind: str, title: str, *, filename: str = "", mime: str = "", size: int = 0, url: str = "",
            meta: dict[str, Any] | None = None, text: str = "", content: bytes | None = None) -> dict:
    with db.tx() as c:
        did = c.execute(
            "INSERT INTO documents(owner,kind,title,filename,mime,size,url,meta,text,content) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (owner, kind, title, filename, mime, size, url, db.dumps(meta or {}), text, content),
        ).lastrowid
    return get_summary(did)


def add_file(owner: str, kind: str, title: str, filename: str, data: bytes) -> dict:
    title = _check(owner, kind, title)
    if not data:
        raise DocError("The file is empty.")
    if len(data) > MAX_BYTES:
        raise DocError(f"File is larger than {MAX_BYTES // (1024 * 1024)} MB.", 413)
    filename = re.sub(r"[^\w.\- ()]+", "_", filename.split("/")[-1].split("\\")[-1])[:120] or "document"
    text, note = extract_text(filename, data)
    mime = {"pdf": "application/pdf", "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "txt": "text/plain", "md": "text/markdown"}[filename.rsplit(".", 1)[-1].lower()]
    return _insert(owner, kind, title or filename, filename=filename, mime=mime, size=len(data),
                   meta={"note": note} if note else {}, text=text, content=data)


def add_text(owner: str, kind: str, title: str, text: str) -> dict:
    title = _check(owner, kind, title)
    text = _clean(text or "")
    if len(text) < 20:
        raise DocError("Paste at least a couple of sentences.")
    return _insert(owner, kind, title or kinds_for(owner)[kind][0], size=len(text.encode()), text=text,
                   mime="text/plain", content=text.encode())


def _check_url(url: str) -> str:
    url = (url or "").strip()
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.netloc or len(url) > 600:
        raise DocError("Enter a full link starting with http:// or https://")
    return url


def add_link(owner: str, kind: str, url: str, title: str = "", abstract: str = "", authors: str = "", year: str = "",
             venue: str = "") -> dict:
    if kind not in LINK_KINDS:
        raise DocError("Links are for preprints and journal articles.")
    title = _check(owner, kind, title)
    url = _check_url(url)
    if not title:
        raise DocError("Add a title (or use “Fetch details”).")
    meta = {k: v.strip()[:2000] for k, v in {"abstract": abstract, "authors": authors, "year": year, "venue": venue}.items()
            if v and v.strip()}
    return _insert(owner, kind, title, url=url, meta=meta, text=_clean(abstract or ""))


def _row_summary(r) -> dict:
    meta = db.loads(r["meta"] or "{}")
    labels = kinds_for(r["owner"])
    return {"id": r["id"], "owner": r["owner"], "kind": r["kind"], "kind_label": labels.get(r["kind"], ("Other",))[0],
            "title": r["title"], "filename": r["filename"], "size": r["size"], "url": r["url"], "meta": meta,
            "text_chars": r["text_len"] or 0, "has_file": bool(r["has_blob"]), "created_at": r["created_at"]}


_COLS = "id,owner,kind,title,filename,mime,size,url,meta,created_at,length(text) AS text_len,(content IS NOT NULL) AS has_blob"


def get_summary(did: int) -> dict:
    r = db.connect().execute(f"SELECT {_COLS} FROM documents WHERE id=?", (did,)).fetchone()
    if not r:
        raise DocError("Document not found.", 404)
    return _row_summary(r)


def list_docs(owner: str) -> list[dict]:
    _owner_ok(owner)
    rows = db.connect().execute(f"SELECT {_COLS} FROM documents WHERE owner=? ORDER BY kind, id", (owner,)).fetchall()
    return [_row_summary(r) for r in rows]


def counts_by_owner() -> dict[str, int]:
    return {r["owner"]: r["n"] for r in db.connect().execute("SELECT owner, COUNT(*) AS n FROM documents GROUP BY owner")}


def get_file(did: int) -> tuple[str, str, bytes]:
    r = db.connect().execute("SELECT title,filename,mime,content FROM documents WHERE id=?", (did,)).fetchone()
    if not r or r["content"] is None:
        raise DocError("No stored file for this item.", 404)
    name = r["filename"] or (re.sub(r"[^\w.\- ]+", "_", r["title"])[:80] + ".txt")
    return name, r["mime"] or "application/octet-stream", bytes(r["content"])


def delete_doc(did: int) -> None:
    with db.tx() as c:
        c.execute("DELETE FROM documents WHERE id=?", (did,))


def delete_owner(owner: str) -> int:
    with db.tx() as c:
        return c.execute("DELETE FROM documents WHERE owner=?", (owner,)).rowcount


# ---- how documents feed matching and readiness ----------------------------

def _gather(owner: str) -> tuple[str, str, dict[str, int]]:
    """(doc_text, pub_text, counts) for one profile."""
    kinds = kinds_for(owner)
    counts: dict[str, int] = {}
    chunks: list[str] = []
    pubs: list[str] = []
    for r in db.connect().execute("SELECT kind,title,text,meta FROM documents WHERE owner=? ORDER BY id", (owner,)):
        _label, key, use_text = kinds.get(r["kind"], ("", None, False))
        if key:
            counts[key] = counts.get(key, 0) + 1
        if key == "publication":
            meta = db.loads(r["meta"] or "{}")
            pubs.append(f"{r['title']} {r['title']} {(meta.get('abstract') or r['text'])[:800]}")
        elif use_text and r["text"]:
            chunks.append(r["text"][:USE_PER_DOC])
    return " ".join(chunks)[:USE_TOTAL], " ".join(pubs)[:USE_TOTAL], counts


def attach_researcher(p, rid: int | None) -> None:
    if rid is None:
        return
    p.doc_text, p.pub_text, p.doc_counts = _gather(f"r:{rid}")


def attach_lab(p) -> None:
    text, pubs, p.doc_counts = _gather("lab")
    p.doc_text = (text + " " + pubs).strip()


def usage(owner: str) -> list[dict]:
    """What the uploaded documents currently count toward, in plain words."""
    _, _, counts = _gather(owner)
    labels = {"personal_statement": "Personal statement / essay", "research_statement": "Research plan",
              "recommendation_letters": "Recommendation letters", "cv": "CV / résumé", "transcripts": "Transcripts",
              "writing_sample": "Writing sample", "portfolio": "Portfolio", "proposal_draft": "Proposal draft",
              "test_scores": "Test scores", "publication": "Publications", "preliminary_data": "Preliminary data",
              "budget": "Budget", "data_management_plan": "Data management plan", "letters_of_support": "Letters of support",
              "irb_approval": "IRB approval", "institutional_signoff": "Institutional sign-off", "cost_share": "Cost share",
              "sam_registration": "SAM.gov / UEI registration"}
    return [{"key": k, "label": labels.get(k, k), "count": n} for k, n in counts.items()]


# ---- optional: fill a link's details from arXiv / Crossref ----------------

_UA = {"User-Agent": "FundIQ-Open (research funding tool; local)"}
_ARXIV = re.compile(r"arxiv\.org/(?:abs|pdf)/([\w.\-/]+?)(?:v\d+)?(?:\.pdf)?(?:$|[?#])", re.IGNORECASE)
_DOI = re.compile(r"(10\.\d{4,9}/[^\s?#]+)", re.IGNORECASE)


def _strip_tags(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def lookup(url: str, client: httpx.Client | None = None) -> dict:
    """Best-effort metadata for an arXiv or DOI link (title, authors, year, venue, abstract).

    Only arxiv.org and api.crossref.org are contacted, and only with the identifier from the link you typed.
    Anything else returns {} so you can fill the fields yourself.
    """
    url = _check_url(url)
    client = client or httpx.Client(timeout=15.0, headers=_UA)
    try:
        m = _ARXIV.search(url)
        if m:
            r = client.get("https://export.arxiv.org/api/query", params={"id_list": m.group(1)})
            r.raise_for_status()
            entry = re.search(r"<entry>(.*?)</entry>", r.text, re.DOTALL)
            if entry:
                e = entry.group(1)
                title = _strip_tags((re.search(r"<title>(.*?)</title>", e, re.DOTALL) or [None, ""])[1])
                summary = _strip_tags((re.search(r"<summary>(.*?)</summary>", e, re.DOTALL) or [None, ""])[1])
                year = (re.search(r"<published>(\d{4})", e) or [None, ""])[1]
                authors = ", ".join(_strip_tags(a) for a in re.findall(r"<name>(.*?)</name>", e, re.DOTALL)[:8])
                if title:
                    return {"kind": "preprint", "title": title, "abstract": summary, "authors": authors, "year": year,
                            "venue": "arXiv"}
        d = _DOI.search(url)
        if d:
            doi = d.group(1).rstrip(".,;)")
            r = client.get(f"https://api.crossref.org/works/{quote(doi, safe='/')}")
            r.raise_for_status()
            msg = r.json().get("message", {})
            title = _strip_tags((msg.get("title") or [""])[0])
            if title:
                issued = (msg.get("issued", {}).get("date-parts") or [[None]])[0][0]
                authors = ", ".join(" ".join(filter(None, [a.get("given"), a.get("family")])) for a in (msg.get("author") or [])[:8])
                venue = _strip_tags((msg.get("container-title") or [""])[0])
                preprint = msg.get("type") == "posted-content" or doi.startswith(("10.1101/", "10.48550/"))
                return {"kind": "preprint" if preprint else "journal_article", "title": title,
                        "abstract": _strip_tags(msg.get("abstract", "")), "authors": authors,
                        "year": str(issued or ""), "venue": venue}
    except (httpx.HTTPError, ValueError, KeyError, json.JSONDecodeError):
        return {}
    return {}
