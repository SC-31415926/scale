"""One publication into a scale-catal document (scale source start | check | finish; tools/curate.py), offline:
the registries are answered by a fake fetch, and the page texts come from a text file (or a PDF made here, when
PyMuPDF is installed)."""

import json

import pytest

from conftest import REPO
from scale import curate, pgraph, rights
from scale.api import ScaleToolkit
from scale.util import ScaleError, load_doc, load_yaml, write_canonical

DOI = "10.9999/Example.2026.42"
TEXT = ("[page 1]\nResults. The copper catalyst gave 42 % selectivity to methanol at about 250 °C; the conver-\n"
        "sion did not exceed 5 %.\n\n[page 2]\nWe conclude that copper is the active phase.\n")
CROSSREF = {"message": {"title": ["Copper catalysts for <i>methanol</i><sup>1</sup> &amp; more"],
                        "author": [{"given": "Ada", "family": "Lovelace"}], "issued": {"date-parts": [[2026, 3, 1]]},
                        "container-title": ["J. Invented Catal."], "type": "journal-article", "publisher": "Nobody",
                        "license": [{"URL": "https://creativecommons.org/licenses/by/4.0/"}],
                        "URL": "https://doi.org/10.9999/example.2026.42"}}


def fake(oa=None, pdf=b"%PDF-1.7 a file"):
    calls = []

    def get(url, headers):
        calls.append(url)
        if url.startswith(curate.CROSSREF):
            return json.dumps(CROSSREF).encode()
        if url.startswith(curate.UNPAYWALL):
            return json.dumps({"best_oa_location": oa}).encode()
        return pdf
    get.calls = calls
    return get


def test_a_doi_is_normalized_and_its_metadata_cleaned():
    for form in (DOI, f"doi:{DOI}", f"https://doi.org/{DOI}", f"http://dx.doi.org/{DOI} "):
        assert curate.normalize_doi(form) == DOI.lower()
    with pytest.raises(ScaleError, match="not a DOI"):
        curate.normalize_doi("example.org/paper")
    get = fake()
    m = curate.resolve_doi(DOI, get=get)
    assert m["title"] == "Copper catalysts for methanol & more" and m["authors"] == ["Ada Lovelace"]
    assert (m["year"], m["published_on"], m["kind"], m["venue"]) == (2026, "2026-03-01", "article", "J. Invented Catal.")
    assert curate.rights_class(m["licences"]) == "open" and m["open_access"] is None
    assert "no open-access copy was looked for" in m["notes"][0] and len(get.calls) == 1     # no address: no lookup
    assert curate.rights_class([]) == "in_copyright" and curate.rights_class(["cc0"]) == "public_domain"


def test_a_doi_is_open_only_by_the_licence_of_its_published_text():
    """The command line reads a DOI's licences by the rule every route into catal-commons follows
    (rights.published_licences): a licence of the accepted manuscript, one for text mining only, or one not yet in
    force does not make the published article open."""
    msg = {**CROSSREF["message"], "license": [
        {"URL": "https://www.elsevier.com/tdm/userlicense/1.0/", "content-version": "tdm"},
        {"URL": "http://creativecommons.org/licenses/by-nc-nd/4.0/", "content-version": "am",
         "start": {"date-parts": [[2027, 3, 1]]}},
        {"URL": "https://creativecommons.org/licenses/by/4.0/", "content-version": "tdm"}]}
    def get(url, headers):
        return json.dumps({"message": msg}).encode()
    m = curate.resolve_doi(DOI, get=get, today="2026-12-21")
    assert m["licences"] == [] and curate.rights_class(m["licences"]) == "in_copyright"
    msg["license"].append({"URL": "https://creativecommons.org/licenses/by/4.0/", "content-version": "vor"})
    assert curate.resolve_doi(DOI, get=get, today="2026-12-21")["licences"] == ["https://creativecommons.org/licenses/by/4.0/"]


def test_start_writes_a_folder_whose_graph_validates(tmp_path):
    (tmp_path / "paper.txt").write_text(TEXT, encoding="utf-8")
    res = curate.start(tmp_path / "w", doi=DOI, text=tmp_path / "paper.txt", repo=REPO, get=fake())
    w = tmp_path / "w"
    slug = "10.9999-example.2026.42"
    assert res["graph"] == f"{slug}.graph.json" and res["rights_class"] == "open" and res["pages"] == 2
    assert {p.name for p in w.iterdir()} >= {res["graph"], "source.json", "rights.yaml", "BRIEF.md", "work", ".gitignore"}
    doc = load_doc(w / res["graph"])
    g = doc["graph"]
    assert g["schema_version"] == pgraph.load_spec(pgraph.spec_for(REPO, None))["version"]
    assert g["follows_domains"] == ["catalysis"] and g["title"] == "Copper catalysts for methanol & more" and DOI.lower() in g["description"]
    src = next(n for n in doc["nodes"] if n["label"] == "Source")
    assert src["id"] == f"ex:pub/source/{slug}" and src["props"]["title"] == "Copper catalysts for methanol & more"
    assert curate.check(w, REPO)["ok"]                                     # the skeleton is valid as written
    assert load_yaml(w / "rights.yaml")["sources"][src["id"]]["class"] == "open"
    assert (w / f"work/texts/{slug}.txt").read_text().startswith("[page 1]\nResults.")
    assert "curate-corpus" in (w / "BRIEF.md").read_text()
    assert "pdfs/" in (w / ".gitignore").read_text().split()
    with pytest.raises(ScaleError, match="already holds"):
        curate.start(w, doi=DOI, text=tmp_path / "paper.txt", repo=REPO, get=fake())


def test_an_open_access_pdf_is_downloaded_only_under_an_open_licence(tmp_path):
    (tmp_path / "paper.txt").write_text(TEXT, encoding="utf-8")
    oa = {"url_for_pdf": "https://repo.example/paper.pdf", "license": "cc-by", "version": "acceptedVersion",
          "host_type": "repository"}
    res = curate.start(tmp_path / "a", doi=DOI, text=tmp_path / "paper.txt", email="curator@example.org", repo=REPO,
                       get=fake(oa))
    assert res["pdf"] == "pdfs/10.9999-example.2026.42.pdf"
    src = load_doc(tmp_path / "a" / res["graph"])["nodes"][0]["props"]
    assert src["retrieved_from"] == oa["url_for_pdf"] and src["text_version"] == "accepted_manuscript"
    res = curate.start(tmp_path / "b", doi=DOI, text=tmp_path / "paper.txt", email="curator@example.org", repo=REPO,
                       get=fake({**oa, "license": None}))
    assert res["pdf"] is None and any("states no open licence" in n for n in res["notes"])
    with pytest.raises(ScaleError, match="not a PDF"):
        curate.start(tmp_path / "c", doi=DOI, email="curator@example.org", repo=REPO, get=fake(oa, pdf=b"<html>"))


def test_a_manuscripts_licence_is_the_readers_to_quote_under_never_the_commons(tmp_path):
    """An open copy that is a manuscript (Unpaywall's acceptedVersion) is read and quoted under its licence in the
    reader's own folder, and its licence is recorded as a manuscript's, so that catal-commons, which keeps quotes only
    under the published text's CC BY or public domain, takes the source as in copyright; the publisher's own copy under
    CC BY counts as the published text's. A public-domain class needs every licence to be public domain."""
    (tmp_path / "paper.txt").write_text(TEXT, encoding="utf-8")
    bare = {"message": {**CROSSREF["message"], "license": []}}
    def get_with(oa):
        def get(url, headers):
            if url.startswith(curate.CROSSREF):
                return json.dumps(bare).encode()
            return json.dumps({"best_oa_location": oa}).encode() if url.startswith(curate.UNPAYWALL) else b"%PDF-1.7 a"
        return get
    am = {"url_for_pdf": "https://repo.example/paper.pdf", "license": "cc-by", "version": "acceptedVersion",
          "host_type": "repository"}
    for name, oa, licence, commons in (("am", am, "cc-by (accepted manuscript)", "in_copyright"),
                                       ("vor", {**am, "version": "publishedVersion", "host_type": "publisher"}, "cc-by",
                                        "open")):
        res = curate.start(tmp_path / name, doi=DOI, text=tmp_path / "paper.txt", email="curator@example.org", repo=REPO,
                           get=get_with(oa))
        entry = next(iter(load_yaml(tmp_path / name / "rights.yaml")["sources"].values()))
        assert res["rights_class"] == entry["class"] == "open" and entry["licence"] == licence, name
        assert rights.commons_rights(entry)["class"] == commons, name
    assert curate.rights_class(["cc0", "http://creativecommons.org/licenses/by-nc-nd/4.0/"]) == "open"
    assert curate.rights_class(["cc0", "https://creativecommons.org/publicdomain/mark/1.0/"]) == "public_domain"


def test_check_holds_quotes_to_the_page_texts_and_finish_makes_what_can_be_shared(tmp_path):
    (tmp_path / "paper.txt").write_text(TEXT, encoding="utf-8")
    crossref = json.loads(json.dumps(CROSSREF))
    res = curate.start(tmp_path / "w", text=tmp_path / "paper.txt", doi=DOI, repo=REPO,
                       get=lambda url, h: json.dumps({**crossref, "message": {**crossref["message"], "license": []}}).encode())
    w, slug = tmp_path / "w", "10.9999-example.2026.42"
    assert res["rights_class"] == "in_copyright"
    gpath = w / res["graph"]
    doc = load_doc(gpath)
    sid = f"ex:pub/source/{slug}"

    def claim(i, quote):
        return {"id": f"ex:pub/{slug}/claim/{i}", "label": "Claim",
                "props": {"name": f"claim {i}", "statement": "Copper is the active phase.", "claim_kind": "finding",
                          "claim_status": "proposed", "origin": "reported",
                          "evidence": [{"source": sid, "locator": "p. 2", "kind": "text", "quote": quote}]}}
    doc["nodes"] += [claim(1, "copper is the active phase"), claim(2, "gold is the active phase")]
    write_canonical(gpath, doc)
    rep = curate.check(w, REPO)
    assert not rep["ok"] and any("no REPORTED_IN link" in e["message"] for e in rep["errors"])
    rep = curate.check(w, REPO, derive_links=True)                 # the links the evidence implies, then the check
    assert not rep["ok"] and [e["record"] for e in rep["errors"]] == [f"ex:pub/{slug}/claim/2"]
    assert rep["quotes_checked_against_text"]
    doc = load_doc(gpath)
    doc["nodes"] = [n for n in doc["nodes"] if not n["id"].endswith("/claim/2")]
    doc["nodes"].append(claim(3, "the conversion did not exceed 5 %"))           # across the line break "conver-\nsion"
    write_canonical(gpath, doc)
    assert curate.check(w, REPO, derive_links=True)["ok"]
    out = curate.finish(w, public=True, bundle=True, title="Copper for methanol", repo=REPO)
    assert (w / out["index"]).is_file() and (w / out["public"]["graph"]).is_file()
    b = out["bundle"]
    assert b["folder"] == "bundle/10-9999-example-2026-42_v1.0.0" and b["title"].startswith("Copper for methanol")
    m = json.loads((w / b["folder"] / "bundle.json").read_text())
    assert m["bundle_id"] == "10-9999-example-2026-42" and (w / b["folder"] / "SHA256SUMS").is_file()


def test_finish_refuses_a_graph_with_errors(tmp_path):
    (tmp_path / "p.txt").write_text(TEXT, encoding="utf-8")
    curate.start(tmp_path / "w", text=tmp_path / "p.txt", pdf=None, doi=DOI, repo=REPO, get=fake())
    g = tmp_path / "w/10.9999-example.2026.42.graph.json"
    doc = load_doc(g)
    doc["nodes"].append({"id": "ex:pub/x/claim/1", "label": "Claim", "props": {"name": "no statement"}})
    write_canonical(g, doc)
    with pytest.raises(ScaleError, match="errors: fix them first"):
        curate.finish(tmp_path / "w", repo=REPO)


def test_the_agent_tools_start_and_check_a_folder(tmp_path):
    tk = ScaleToolkit(workspace=tmp_path, repo=REPO)
    (tmp_path / "paper.txt").write_text(TEXT, encoding="utf-8")
    res = tk.call("source_start", {"text": "paper.txt", "folder": "study"})
    assert "error" not in res and res["graph"] == "paper.graph.json"
    assert tk.call("source_check", {"folder": "study"})["ok"]
    assert "error" in tk.call("source_start", {})


def test_a_pdf_is_read_into_page_texts(tmp_path):
    fitz = pytest.importorskip("fitz")
    pdf = fitz.open()
    for line in ("Results. The copper catalyst gave 42 % selectivity to methanol.", "We conclude that copper is active."):
        pdf.new_page().insert_text((72, 72), line)
    pdf.save(tmp_path / "Paper One.pdf")
    res = curate.start(tmp_path / "w", pdf=tmp_path / "Paper One.pdf", repo=REPO)
    assert res["pages"] == 2 and res["pdf"] == "pdfs/paper-one.pdf"
    src = load_doc(tmp_path / "w" / res["graph"])["nodes"][0]["props"]
    assert len(src["text_sha256"]) == 64 and src["retrieved_from"] == res["pdf"]
    assert "[page 2]\nWe conclude" in (tmp_path / "w/work/texts/paper-one.txt").read_text()


def test_check_counts_the_gaps_and_warns_of_symbols_the_text_layer_lost(tmp_path):
    from scale.util import write_canonical
    (tmp_path / "paper.txt").write_text("[page 1]\nReduced at 250 \x04C and \x03 0.8 V for a long title.\n", encoding="utf-8")
    title = "A title much longer than forty characters, which the working folder keeps whole"
    res = curate.start(tmp_path / "w", text=tmp_path / "paper.txt", repo=REPO, project=None)
    g = tmp_path / "w" / res["graph"]
    doc = load_doc(g)
    doc["graph"]["title"] = title
    src = doc["nodes"][0]
    src["props"]["unmodeled"] = ["a halogen source's role in the synthesis"]
    src["props"]["evidence"] = [{"source": src["id"], "locator": "p. 1", "kind": "text", "quote": "250 \x04C"}]
    write_canonical(g, doc)
    (tmp_path / "w/work/gaps").mkdir(parents=True)
    (tmp_path / "w/work/gaps/GAP-1.json").write_text("{}")
    out = curate.check(tmp_path / "w", REPO)
    assert out["gaps"] == 2 and out["gaps_by_kind"] == {"files": 1, "unmodeled": 1, "on_records": 0}
    assert len(out["text_symbols"]) == 2 and "control characters" in out["text_symbols"][0]


def test_start_keeps_a_long_title_whole(tmp_path, monkeypatch):
    long = "Chloride-promoted copper catalysts for the electroreduction of carbon dioxide to multicarbon products"
    monkeypatch.setitem(CROSSREF["message"], "title", [long])
    (tmp_path / "paper.txt").write_text(TEXT, encoding="utf-8")
    res = curate.start(tmp_path / "w", doi=DOI, text=tmp_path / "paper.txt", repo=REPO, get=fake())
    doc = load_doc(tmp_path / "w" / res["graph"])
    project = next(n for n in doc["nodes"] if n["label"] == "Project")
    assert doc["graph"]["title"] == long and project["props"]["name"] == f"Study of {long}"


def test_a_text_read_elsewhere_keeps_its_doi_and_its_pdfs_digest_and_an_unresolved_doi_is_kept(tmp_path):
    """The graph explorer reads the PDF in the browser and gives start its text, the DOI it found on the first pages,
    Crossref's answer (the worker has no network) and the PDF's sha256: the Source carries all of it, as a PDF read
    here would, so catal-commons recognizes the source by DOI and by file. Without Crossref the DOI is kept, with a
    note, when lookup_optional; the command line still stops."""
    (tmp_path / "paper.txt").write_text(TEXT, encoding="utf-8")
    sha = "ab" * 32
    curate.start(tmp_path / "a", text=tmp_path / "paper.txt", doi=DOI, text_sha256=sha, get=fake(), repo=REPO,
                 lookup_optional=True)
    doc = load_doc(next((tmp_path / "a").glob("*.graph.json")))
    src = next(n for n in doc["nodes"] if n["label"] == "Source")
    assert src["id"] == f"ex:pub/source/{DOI.lower().replace('/', '-')}"
    assert (src["props"]["doi"], src["props"]["year"], src["props"]["text_sha256"]) == (DOI.lower(), 2026, sha)
    assert src["props"]["title"].startswith("Copper catalysts for methanol")

    def offline(url, headers):
        raise OSError("no network")
    res = curate.start(tmp_path / "b", text=tmp_path / "paper.txt", doi=DOI, get=offline, repo=REPO, lookup_optional=True)
    src = next(n for n in load_doc(next((tmp_path / "b").glob("*.graph.json")))["nodes"] if n["label"] == "Source")
    assert src["props"]["doi"] == DOI.lower() and "year" not in src["props"] and "text_sha256" not in src["props"]
    assert any("the DOI is kept" in x for x in res["notes"])
    assert "lacks its title, year" in (tmp_path / "b/BRIEF.md").read_text()      # the model is asked to fill them
    with pytest.raises(ScaleError, match="Crossref could not resolve"):
        curate.start(tmp_path / "c", text=tmp_path / "paper.txt", doi=DOI, get=offline, repo=REPO)
    # with nothing known, the brief asks for the DOI too
    curate.start(tmp_path / "d", text=tmp_path / "paper.txt", repo=REPO)
    assert "lacks its doi, title, year" in (tmp_path / "d/BRIEF.md").read_text()


def test_a_registry_title_spread_over_lines_keeps_its_subscripts_on_their_formula():
    assert curate.clean("efficient CO\n   <sub>2</sub>\n   electroreduction &amp; more") == "efficient CO2 electroreduction & more"
