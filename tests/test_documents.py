"""Profile documents: upload, extraction, links, and how they feed fit scores and the readiness checklist."""
import io
import zipfile

import httpx
import pytest
from fastapi.testclient import TestClient

from fundiq import documents, store
from fundiq.app import app
from fundiq.matching import Corpus, match_researcher, opportunity_text, tokenize
from fundiq.readiness import analyze
from fundiq.schemas import Opportunity

client = TestClient(app)

ESSAY = ("I study quantum sensing with nitrogen-vacancy diamond magnetometers and cryogenic photonics. "
         "My research builds quantum sensors for biomedical imaging and I want to continue this work as a doctoral student.")


def _researcher(**kw) -> int:
    body = {"name": "Ada", "career_stage": "phd", "citizenship": ["US"], "research_interests": ["biology"], "gpa": 3.9} | kw
    return client.post("/api/researchers", json=body).json()["id"]


def _upload(owner, kind, name, data, title=""):
    return client.post("/api/documents/file", params={"owner": owner, "kind": kind, "filename": name, "title": title},
                       content=data, headers={"content-type": "application/octet-stream"})


def _docx(text: str) -> bytes:
    xml = ('<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
           + "".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in text.split("\n")) + "</w:body></w:document>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", xml)
    return buf.getvalue()


def _pdf(text: str) -> bytes:
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % off for off in offsets)
    return out + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objs) + 1, xref)


def test_upload_text_file_list_download_and_delete():
    rid = _researcher()
    r = _upload(f"r:{rid}", "personal_statement", "my statement.txt", ESSAY.encode(), "Statement v2")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["title"] == "Statement v2" and d["text_chars"] > 100 and d["has_file"]
    listing = client.get("/api/documents", params={"owner": f"r:{rid}"}).json()
    assert [i["id"] for i in listing["items"]] == [d["id"]]
    assert {"key": "personal_statement", "label": "Personal statement / essay", "count": 1} in listing["counts_toward"]
    dl = client.get(f"/api/documents/{d['id']}/download")
    assert dl.content == ESSAY.encode()
    assert dl.headers["x-content-type-options"] == "nosniff" and "attachment" in dl.headers["content-disposition"]
    assert client.delete(f"/api/documents/{d['id']}").status_code == 200
    assert client.get("/api/documents", params={"owner": f"r:{rid}"}).json()["items"] == []


def test_docx_and_pdf_text_is_extracted_locally():
    rid = _researcher()
    docx = _upload(f"r:{rid}", "essay", "e.docx", _docx("Wearable sensors for sprint biomechanics\nSecond paragraph"))
    assert docx.status_code == 200 and docx.json()["text_chars"] > 30
    pdf = _upload(f"r:{rid}", "cv", "cv.pdf", _pdf("Machine learning for movement analysis"))
    assert pdf.status_code == 200 and pdf.json()["text_chars"] > 10, pdf.text
    texts = [r["text"] for r in documents.db.connect().execute("SELECT text FROM documents")]
    assert any("sprint biomechanics" in t for t in texts) and any("movement analysis" in t for t in texts)


def test_pasted_text_counts_as_a_document():
    rid = _researcher()
    r = client.post("/api/documents/text", json={"owner": f"r:{rid}", "kind": "research_statement", "text": ESSAY})
    assert r.status_code == 200 and r.json()["has_file"]
    assert client.post("/api/documents/text", json={"owner": f"r:{rid}", "kind": "essay", "text": "too short"}).status_code == 400


def test_upload_validation(monkeypatch):
    rid = _researcher()
    o = f"r:{rid}"
    assert _upload(o, "essay", "x.exe", b"MZ....").status_code == 415
    assert _upload(o, "essay", "x.pdf", b"not a pdf").status_code == 400
    assert _upload(o, "essay", "x.docx", b"not a zip").status_code == 400
    assert _upload(o, "nonsense", "x.txt", b"hello hello hello hello").status_code == 400
    assert _upload("r:9999", "essay", "x.txt", b"hello hello hello hello").status_code == 404
    assert _upload("lab", "recommendation_letter", "x.txt", b"hello hello hello hello").status_code == 400  # not a lab kind
    assert _upload(o, "essay", "x.txt", b"").status_code == 400
    monkeypatch.setattr(documents, "MAX_BYTES", 50)
    assert _upload(o, "essay", "big.txt", b"x" * 200).status_code == 413
    # a corrupt-but-well-formed-looking PDF is stored without text instead of failing the upload
    bad = _upload(o, "cv", "bad.pdf", b"%PDF-1.4\ngarbage")
    assert bad.status_code == 200 and bad.json()["text_chars"] == 0 and bad.json()["meta"].get("note")


def test_links_validate_and_count_as_publications():
    rid = _researcher()
    o = f"r:{rid}"
    ok = client.post("/api/documents/link", json={"owner": o, "kind": "preprint", "url": "https://arxiv.org/abs/2401.00001",
                                                   "title": "Sprint biomechanics from wearable IMUs", "abstract": "We estimate ground reaction forces."})
    assert ok.status_code == 200
    for bad in ("javascript:alert(1)", "ftp://x.org/a", "not a url", ""):
        assert client.post("/api/documents/link", json={"owner": o, "kind": "preprint", "url": bad, "title": "t"}).status_code == 400
    assert client.post("/api/documents/link", json={"owner": o, "kind": "essay", "url": "https://x.org", "title": "t"}).status_code == 400
    assert client.post("/api/documents/link", json={"owner": o, "kind": "preprint", "url": "https://x.org"}).status_code == 400  # no title
    assert {"key": "publication", "label": "Publications", "count": 1} in client.get("/api/documents", params={"owner": o}).json()["counts_toward"]


def test_lookup_arxiv_and_crossref_with_mock_transport():
    atom = ("<feed><entry><title>Quantum   sensing\nat scale</title><summary> A short abstract. </summary>"
            "<published>2024-03-05T00:00:00Z</published><author><name>Ada Lovelace</name></author></entry></feed>")

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "export.arxiv.org":
            assert req.url.params["id_list"] == "2403.01234"
            return httpx.Response(200, text=atom)
        if req.url.host == "api.crossref.org":
            return httpx.Response(200, json={"message": {"title": ["A Journal Paper"], "container-title": ["Nature Methods"],
                                                          "issued": {"date-parts": [[2023]]}, "type": "journal-article",
                                                          "author": [{"given": "Grace", "family": "Hopper"}],
                                                          "abstract": "<jats:p>Abstract text</jats:p>"}})
        return httpx.Response(404)

    c = httpx.Client(transport=httpx.MockTransport(handler))
    a = documents.lookup("https://arxiv.org/abs/2403.01234v2", client=c)
    assert a["kind"] == "preprint" and a["title"] == "Quantum sensing at scale" and a["year"] == "2024" and a["authors"] == "Ada Lovelace"
    j = documents.lookup("https://doi.org/10.1038/s41592-023-01234-5", client=c)
    assert j["kind"] == "journal_article" and j["venue"] == "Nature Methods" and j["abstract"] == "Abstract text" and j["year"] == "2023"
    assert documents.lookup("https://example.org/my-lab-page", client=c) == {}          # unknown sites are never scraped
    with pytest.raises(documents.DocError):
        documents.lookup("javascript:alert(1)", client=c)


def test_documents_improve_fit_and_explain_why():
    quantum = Opportunity(kind="fellowship", title="Quantum Sensing Graduate Fellowship", funder="F", fields=["quantum sensing", "photonics"],
                          summary="Quantum sensors, nitrogen-vacancy magnetometry and photonics for imaging.", career_stages=["phd"])
    other = Opportunity(kind="fellowship", title="Medieval History Fellowship", funder="F", fields=["history"], summary="Archives and manuscripts.")
    corpus = Corpus([tokenize(opportunity_text(o)) for o in (quantum, other)])
    rid = _researcher(research_interests=["physics"])
    before = {m.opportunity.title: m for m in match_researcher(store.get_researcher(rid), [quantum, other], corpus)}
    _upload(f"r:{rid}", "personal_statement", "s.txt", ESSAY.encode())
    after = {m.opportunity.title: m for m in match_researcher(store.get_researcher(rid), [quantum, other], corpus)}
    assert after["Quantum Sensing Graduate Fellowship"].score > before["Quantum Sensing Graduate Fellowship"].score
    assert any("Your documents also point to" in r for r in after["Quantum Sensing Graduate Fellowship"].reasons)
    assert after["Medieval History Fellowship"].score <= before["Medieval History Fellowship"].score + 1


def test_recommendation_letter_text_is_never_used_for_matching():
    rid = _researcher(research_interests=["physics"])
    _upload(f"r:{rid}", "recommendation_letter", "letter.txt", ESSAY.encode())
    r = store.get_researcher(rid)
    assert r.doc_text == "" and r.pub_text == "" and r.doc_counts == {"recommendation_letters": 1}


def test_readiness_uses_uploads_and_counts_letters():
    fellowship = Opportunity(kind="fellowship", title="GRFP-like", funder="F", career_stages=["phd"],
                             description="Requires a personal statement, three letters of recommendation and at least one publication.")
    rid = _researcher()
    o = f"r:{rid}"

    def reqs():
        return {r["key"]: r for r in analyze(fellowship, store.get_researcher(rid), fit=80)["requirements"]}

    assert reqs()["personal_statement"]["status"] == "missing" and reqs()["publications"]["status"] == "missing"
    _upload(o, "personal_statement", "s.txt", ESSAY.encode())
    _upload(o, "recommendation_letter", "l1.txt", b"letter one " * 10)
    client.post("/api/documents/link", json={"owner": o, "kind": "journal_article", "url": "https://doi.org/10.1/x", "title": "A paper"})
    r = reqs()
    assert r["personal_statement"]["status"] == "met" and "uploaded" in r["personal_statement"]["detail"].lower()
    assert r["publications"]["status"] == "met"
    assert r["recommendation_letters"]["status"] == "missing" and "1 of 3" in r["recommendation_letters"]["detail"]
    for i in (2, 3):
        _upload(o, "recommendation_letter", f"l{i}.txt", b"letter again " * 10)
    assert reqs()["recommendation_letters"]["status"] == "met"


def test_deleting_a_researcher_deletes_their_documents_and_profiles_never_leak_text():
    rid = _researcher()
    _upload(f"r:{rid}", "essay", "e.txt", ESSAY.encode())
    body = client.get("/api/researchers").json()[0]
    assert "doc_text" not in body and "pub_text" not in body and "doc_counts" not in body
    client.delete(f"/api/researchers/{rid}")
    assert documents.db.connect().execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 0


def test_lab_documents_feed_the_lab_checklist_and_gate_applies(monkeypatch):
    assert _upload("lab", "budget", "b.txt", b"budget line items " * 5).status_code == 200
    lab = store.get_lab()
    assert lab.doc_counts == {"budget": 1}
    monkeypatch.setenv("FUNDIQ_ACCESS_TOKEN", "t0k")
    assert client.get("/api/documents?owner=lab").status_code == 401
    assert client.get("/api/documents?owner=lab", headers={"x-fundiq-token": "t0k"}).status_code == 200


def test_demo_data_includes_documents_and_removes_them():
    from fundiq import demo

    demo.load()
    marcus = next(r for r in store.list_researchers() if r.name.startswith("Marcus"))
    assert marcus.doc_counts == {"personal_statement": 1, "recommendation_letters": 2, "publication": 1}
    assert store.get_lab().doc_counts == {"publication": 1}
    demo.remove()
    assert documents.db.connect().execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 0
