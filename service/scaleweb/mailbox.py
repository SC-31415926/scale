"""Collect the private copies of papers from the mailbox (service/source-mailbox) into the archive on this computer.

    python -m scaleweb.mailbox                 # collect what waits, once
    python -m scaleweb.mailbox --watch 300     # and again every 300 seconds
    python -m scaleweb.mailbox --forget KEY --by LOGIN     # delete the copy a contributor asked to be deleted

This computer asks the mailbox; nothing reaches in, so it may sit behind a campus network. Each paper (its PDF, its page
text, what identifies it, who agreed and when) is checked against its digests, kept in the archive (archive.py: the
folder ``--recurate`` curates again from) and only then deleted from the mailbox: a stop in between loses nothing, and the
next run takes it again. A PDF whose text prints neither the DOI nor the title it was sent as is set aside in
``unmatched/`` for a person. ``index.csv`` lists the archive: DOI, title, year, authors, venue and folder, what a paper is
found by in an index of the literature.

Settings (the environment): ``SCALE_MAILBOX_URL``; the key, in ``SCALE_MAILBOX_KEY`` or a file only you can read
(``SCALE_MAILBOX_KEY_FILE``); ``SCALE_WEB_ARCHIVE``, a private folder outside any repository.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable

from .archive import Archive

ITEM = re.compile(r"[a-z0-9-]{1,39}/[0-9a-f]{64}")
COLUMNS = ("doi", "title", "year", "authors", "venue", "folder", "source_id", "github", "agreed_at", "pdf_sha256")
Ask = Callable[[str, str], bytes]


def client(url: str, key: str) -> Ask:
    """Ask the mailbox ``(method, path)``, with the key; only over https (or to this computer, for a test)."""
    u = urllib.parse.urlparse(url)
    if u.scheme != "https" and u.hostname not in ("localhost", "127.0.0.1"):
        raise SystemExit("SCALE_MAILBOX_URL must be https: the key goes with every request")

    def ask(method: str, path: str) -> bytes:
        req = urllib.request.Request(url.rstrip("/") + path, method=method,
                                     headers={"Authorization": f"Bearer {key}", "User-Agent": "scale-mailbox"})
        with urllib.request.urlopen(req, timeout=120) as r:      # noqa: S310  (https, checked above)
            return r.read()
    return ask


def _letters(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def is_paper(meta: dict, text: str) -> bool:
    """Whether the text prints the DOI or the title the paper was sent as."""
    doi, title = str(meta.get("doi") or "").lower(), _letters(str(meta.get("title") or ""))
    return bool(doi and re.search(re.escape(doi) + r"(?![a-z0-9])", text.lower())) or \
        (len(title) >= 20 and title in _letters(text))


def _outside_git(root: Path) -> None:
    """Papers are never kept inside a repository, where one commit could publish them."""
    for d in (root, *root.parents):
        if (d / ".git").exists():
            raise SystemExit(f"{root} is inside the repository {d}: choose a private folder outside it")


def take(ask: Ask, item: str, archive: Archive) -> dict:
    """One paper: fetched, checked, kept, and then deleted from the mailbox."""
    from scale import rights
    if not ITEM.fullmatch(item):
        raise ValueError(f"not a paper's name: {item!r}")
    meta = json.loads(ask("GET", f"/papers/{item}/meta.json"))
    pdf, pages = ask("GET", f"/papers/{item}/paper.pdf"), ask("GET", f"/papers/{item}/pages.txt")
    login, sha = item.split("/")
    if hashlib.sha256(pdf).hexdigest() != sha or hashlib.sha256(pages).hexdigest() != meta.get("text_sha256"):
        raise ValueError(f"{item}: the files are not the ones that were sent; left in the mailbox")
    text = pages.decode("utf-8")
    about = {k: meta.get(k) for k in ("year", "authors", "venue", "source_id", "pdf_sha256", "agreed_to", "agreed_at")}
    if not is_paper(meta, text):
        d = archive.root / "unmatched" / f"{login}-{sha[:16]}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "paper.pdf").write_bytes(pdf)
        (d / "pages.txt").write_bytes(pages)
        (d / "sent-as.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        ask("DELETE", f"/papers/{item}")
        return {"title": meta.get("title"), "kept": False, "folder": str(d.relative_to(archive.root))}
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", str(meta.get("slug") or "source")).strip(".-") or "source"
    licence = str(meta.get("licence") or "")
    entry = {"class": rights.reusable_class(licence) or "in_copyright", "licence": licence or "not verified",
             "basis": "the licence Crossref records with the DOI" if licence else "no open licence found at Crossref"}
    with tempfile.TemporaryDirectory(dir=archive.root) as tmp:
        (Path(tmp) / f"{slug}.txt").write_bytes(pages)
        (Path(tmp) / "paper.pdf").write_bytes(pdf)
        key = archive.keep(Path(tmp) / f"{slug}.txt", doi=meta.get("doi"), title=meta.get("title"), rights=entry, login=login,
                           consent=True, schema_version=meta.get("schema_version"), graph_sha256=None,
                           pdf=Path(tmp) / "paper.pdf", about=about, by_agreement=True)
    if not key or archive.pdf(key) is None:
        raise ValueError(f"{item}: the archive did not keep it; left in the mailbox")
    ask("DELETE", f"/papers/{item}")
    return {"title": meta.get("title"), "kept": True, "folder": key}


def write_index(archive: Archive) -> Path:
    """``index.csv``: what each kept paper is, and its folder."""
    out, tmp = archive.root / "index.csv", archive.root / ".index.csv.part"
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(COLUMNS)
        for m in archive.entries():
            a = m.get("about") or {}
            row = {**a, "doi": m.get("doi"), "title": m.get("title"), "folder": m["sha256"], "authors": "; ".join(a.get("authors") or []),
                   "github": "; ".join(c["github"] for c in m.get("consents") or [])}
            # a cell a spreadsheet would run as a formula is written as text
            w.writerow([("'" + str(v)) if str(v)[:1] in "=+-@" and str(v) else v for v in ("" if row.get(c) is None else row[c] for c in COLUMNS)])
    tmp.replace(out)
    return out


def collect(ask: Ask, archive: Archive) -> dict:
    """Everything that waits. One paper's failure is that paper's: it stays in the mailbox and the rest go on."""
    archive.root.mkdir(parents=True, exist_ok=True)
    archive.root.chmod(0o700)
    done, failed = [], []
    for item in json.loads(ask("GET", "/papers"))["papers"]:
        try:
            done.append(take(ask, item, archive))
        except (OSError, ValueError, KeyError) as e:
            failed.append({"item": item, "why": str(e)})
    write_index(archive)
    return {"collected": done, "failed": failed}


def _key() -> str:
    if os.environ.get("SCALE_MAILBOX_KEY"):
        return os.environ["SCALE_MAILBOX_KEY"].strip()
    p = Path(os.environ.get("SCALE_MAILBOX_KEY_FILE") or "").expanduser()
    if not p.is_file():
        raise SystemExit("set SCALE_MAILBOX_KEY_FILE to a file that holds the mailbox's key")
    if p.stat().st_mode & 0o077:
        raise SystemExit(f"{p} can be read by others: chmod 600 {p}")
    return p.read_text(encoding="utf-8").strip()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scaleweb.mailbox", description=__doc__.split("\n")[0])
    ap.add_argument("--watch", type=int, metavar="SECONDS", help="collect again every SECONDS (60 at least)")
    ap.add_argument("--forget", metavar="KEY", help="delete the kept paper in this folder of the archive")
    ap.add_argument("--by", metavar="LOGIN", help="the GitHub login that asks (--forget)")
    a = ap.parse_args(argv)
    if not os.environ.get("SCALE_WEB_ARCHIVE"):
        raise SystemExit("set SCALE_WEB_ARCHIVE to the private folder papers are kept in")
    archive = Archive(Path(os.environ["SCALE_WEB_ARCHIVE"]).expanduser().resolve())
    _outside_git(archive.root)
    if a.forget:
        ok = bool(a.by) and archive.forget(a.forget, a.by.lower())
        if ok:
            write_index(archive)
        print("withdrawn" if ok else "nothing withdrawn: no such paper kept by that login's agreement")
        return 0 if ok else 1
    ask = client(os.environ.get("SCALE_MAILBOX_URL", ""), _key())
    while True:
        try:
            res = collect(ask, archive)
        except OSError as e:                       # offline, or the mailbox does not answer: said, and tried again
            res = {"collected": [], "failed": [{"item": "the mailbox", "why": str(e)}]}
        if res["collected"] or res["failed"] or not a.watch:
            print(json.dumps(res, ensure_ascii=False), flush=True)
        if not a.watch:
            return 1 if res["failed"] else 0
        time.sleep(max(60, a.watch))


if __name__ == "__main__":
    sys.exit(main())
