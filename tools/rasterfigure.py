"""Raster figures for curation by lines: each panel the drawing could not give (an embedded image, a scanned page, axes
that cannot be calibrated) cropped from the page image for a reader that looks at it, and what the reader reads made a
reading like a vector panel's, so the model cites its points the same way (``@fig2b:s1.m3``).

    python -m scale.rasterfigure jobs <folder>                    # the crops and one prompt per panel
    python -m scale.rasterfigure read <folder> --model <id> [--reads 2] [--base-url ... --key-env VAR]

**Jobs.** :func:`jobs` writes, for each such panel of :func:`scale.figurerows.read_figures`, the panel cropped from
the PDF page with a margin for its tick labels (``work/figures/raster/<job>.png``, ``<job>`` the figure key and
panel letter: ``fig2b``) and the prompt a reader answers (``<job>.md``: the caption, the panel and the reading
format), listed in ``work/figures/raster/jobs.json``. The crops reproduce part of the source's pages: like the page
images, they stay local.

**Readings.** A reader (a person, an agent or a vision-capable model through :func:`read`) writes
``<job>.r1.txt`` and, read again without seeing the first, ``<job>.r2.txt``: one line per plotted point, its series,
the series' legend label, x, y and the reading's uncertainty in y::

    axes x="Potential (V vs RHE)" y="Faradaic efficiency (%)"
    s1 "Cu" -0.8 45.2 1.5
    s2 "CuZn" "Cu foil" 12.0 0.5          # a category on x, quoted
    panel b                               # an image holding lettered panels: each panel's points after its letter
    none "a micrograph: nothing plotted"

**Merge.** :func:`merge` turns the readings into panels of the readings dictionary. With two readings a point is
kept where both read it (the same series by legend, the same x or the other reading's series interpolated at its x,
y within twice :data:`scale.pagereading.FIGURE_TOLERANCE` or 3 % of the panel's span): its y the mean, its
uncertainty the larger of the two given and half their difference. A point only one reading has is kept as read
once; two readings that disagree beyond that are left out and listed in the panel's ``unconfirmed``. One reading alone gives its points with the uncertainty it gave, the evidence noting
that it was read once. The evidence is ``kind: figure, reading: vision`` with the panel's region; the compiler checks
each value against it as it does a vector reading's.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shlex
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import figurerows, sourcetext
from .pagereading import FIGURE_TOLERANCE

DPI = 200
MARGIN = (0.06, 0.01, 0.02, 0.03)        # page fractions added left, top, right, bottom: tick labels outside a region
NUMBER = re.compile(r"^[-−+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?$")

PROMPT = """Read the plotted values of figure panel `{job}` from the image (its page region, cropped with a margin).

Caption: {caption}

Write one line per plotted point (a marker, a bar's top, a labelled point; a curve: read it at regular x steps where
it can be told apart, at most 25 points), nothing else:

    axes x="<x axis title and unit as printed>" y="<y axis title and unit as printed>"
    <series> "<the series' legend label, or the caption's name for it>" <x> <y> <uncertainty in y>

- If the image holds several lettered panels (a), (b) ..., start each with a line `panel <letter>` and give its own
  axes line; read every panel that plots values.
- <series> is s1, s2 ... one per plotted series (a colour or marker), the same for every point of that series.
- x and y as numbers read off the axes (calibrate on two numbered ticks); a category on x (a bar per catalyst) in
  quotes. The uncertainty is the larger of how finely you can read the point and its plotted error bar.
- A point from other work (marked with a reference) is not read. A point you cannot read is left out; never guess.
- If nothing is plotted (a micrograph, a photograph, a scheme), write one line: none "<what it shows>"
"""


def _job_name(key: str, panel: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", f"{key}{panel}")


def jobs(folder: Path, readings: dict[str, dict]) -> list[dict]:
    """The panels to read by eye, each cropped and given its prompt (module docstring); the list kept in jobs.json."""
    folder = Path(folder)
    d = folder / "work" / "figures" / "raster"
    out = []
    fitz = sourcetext._fitz()
    for key, r in readings.items():
        panels = [p for p in r.get("panels") or [] if "refused" in p]
        if not panels or not r.get("pdf"):
            continue
        d.mkdir(parents=True, exist_ok=True)
        with fitz.open(r["pdf"]) as doc:
            page = doc[r["pdf_page"] - 1]
            W, H = page.rect.width, page.rect.height
            for p in panels:
                name = _job_name(key, p["panel"])
                x0, y0, x1, y1 = p["region"]
                box = (max(0.0, x0 - MARGIN[0]), max(0.0, y0 - MARGIN[1]), min(1.0, x1 + MARGIN[2]),
                       min(1.0, y1 + MARGIN[3]))
                png = d / f"{name}.png"
                page.get_pixmap(clip=fitz.Rect(box[0] * W, box[1] * H, box[2] * W, box[3] * H), dpi=DPI).save(png)
                (d / f"{name}.md").write_text(PROMPT.format(job=name, caption=r.get("caption") or ""), encoding="utf-8")
                out.append({"job": name, "figure": key, "panel": p["panel"], "page": r.get("page"),
                            "pdf_page": r["pdf_page"], "region": p["region"], "png": str(png), "why": p["refused"]})
    if out:
        (d / "jobs.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


# ------------------------------------------------------------------------------------------ reading
def parse(text: str) -> dict:
    """A reading: {"axes": {...}, "panel_axes": {letter: {...}}, "points": [{"panel", "series", "legend", "x", "y",
    "u_y"}], "none": str | None, "problems": [...]}; a ``panel b`` line puts the points after it on panel b."""
    out: dict = {"axes": {}, "points": [], "none": None, "problems": []}
    panel = ""
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip().strip("`")
        if not line:
            continue
        try:
            tok = shlex.split(line)
        except ValueError:
            out["problems"].append(f"line {n}: unbalanced quotes")
            continue
        if tok[0] == "panel" and len(tok) == 2 and re.match(r"^\(?([a-j])\)?$", tok[1]):
            panel = tok[1].strip("()")
        elif tok[0] == "axes":
            out.setdefault("panel_axes", {})[panel] = dict(t.split("=", 1) for t in tok[1:] if "=" in t)
            out["axes"] = out["panel_axes"].get("", {})
        elif tok[0] == "none":
            out["none"] = " ".join(tok[1:]) or "nothing plotted"
        elif re.match(r"^s\d+$", tok[0]) and len(tok) in (4, 5):
            legend, xs, ys = tok[1], tok[2], tok[3]
            u = tok[4] if len(tok) >= 5 else None
            if not NUMBER.match(ys.replace("−", "-")):
                out["problems"].append(f"line {n}: y {ys!r} is not a number")
                continue
            x = float(xs.replace("−", "-")) if NUMBER.match(xs.replace("−", "-")) else xs
            uy = float(u) if u is not None and NUMBER.match(u) else None
            out["points"].append({"panel": panel, "series": tok[0], "legend": legend, "x": x,
                                  "y": float(ys.replace("−", "-")), "u_y": uy})
        else:
            out["problems"].append(f"line {n}: not a point line (s1 \"label\" x y u)")
    return out


def _agree(a: float, b: float) -> bool:
    rel, ab = FIGURE_TOLERANCE
    return abs(a - b) <= max(rel * max(abs(a), abs(b)), ab) + 1e-9


def _same_x(a, b) -> bool:
    if isinstance(a, str) or isinstance(b, str):
        return str(a).strip().lower() == str(b).strip().lower()
    return _agree(a, b)


def _series_key(p: dict) -> tuple:
    return (p.get("panel") or "", (p.get("legend") or "").strip().lower() or p["series"])


def _interp(pts: list[dict], x: float) -> float | None:
    """y of a series at x by linear interpolation between its two nearest points around x, else None."""
    num = sorted((q["x"], q["y"]) for q in pts if isinstance(q["x"], (int, float)))
    for (x0, y0), (x1, y1) in zip(num, num[1:]):
        if x0 <= x <= x1 and x1 > x0:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return None


def consensus(r1: dict, r2: dict | None) -> tuple[list[dict], list[str]]:
    """The points of two independent readings made one (module docstring): a point both read (the same series by its
    legend, the same x; or the other reading's series interpolated at its x) within the tolerance is their mean; a
    point only one reading has is kept as read once; two readings further apart than three tolerances are left out
    and listed, as is a point one reading has where the other's series disagrees."""
    if r2 is None:
        return [dict(p, reads=1) for p in r1["points"]], []
    ys = [p["y"] for p in r1["points"] + r2["points"]]
    span = (max(ys) - min(ys)) if ys else 0.0

    def tol(a: float, b: float) -> float:
        rel, ab = FIGURE_TOLERANCE
        return max(rel * max(abs(a), abs(b)), ab, 0.03 * span)
    by2: dict[tuple, list[dict]] = {}
    for q in r2["points"]:
        by2.setdefault(_series_key(q), []).append(q)
    kept, unconfirmed, used = [], [], set()
    for p in r1["points"]:
        where = f"{p.get('panel') or ''}{' ' if p.get('panel') else ''}{p['series']} x={p['x']}"
        other = by2.get(_series_key(p)) or [q for q in r2["points"] if q.get("panel") == p.get("panel")
                                              and q["series"] == p["series"]]
        hit = next((q for q in other if id(q) not in used and _same_x(p["x"], q["x"])), None)
        y2 = hit["y"] if hit else (_interp(other, p["x"]) if isinstance(p["x"], (int, float)) else None)
        if hit:
            used.add(id(hit))
        if y2 is None:
            kept.append(dict(p, reads=1))
            continue
        d = abs(p["y"] - y2)
        if d > 2 * tol(p["y"], y2):
            unconfirmed.append(f"{where}: y read {p['y']:g} and {y2:g}")
            continue
        u = max(p["u_y"] or 0, (hit or {}).get("u_y") or 0, d / 2)
        kept.append(dict(p, y=(p["y"] + y2) / 2, u_y=u or None, reads=2))
    by1: dict[tuple, list[dict]] = {}
    for p in r1["points"]:
        by1.setdefault(_series_key(p), []).append(p)
    for q in r2["points"]:
        if id(q) in used:
            continue
        other = by1.get(_series_key(q)) or []
        y1 = _interp(other, q["x"]) if isinstance(q["x"], (int, float)) else None
        if y1 is not None and abs(q["y"] - y1) > 2 * tol(q["y"], y1):
            unconfirmed.append(f"{q.get('panel') or ''}{q['series']} x={q['x']}: y read {q['y']:g}, other reading "
                               f"{y1:g}")
            continue
        series = (other[0]["series"] if other else q["series"])
        kept.append(dict(q, series=series, reads=2 if y1 is not None else 1,
                         y=(q["y"] + y1) / 2 if y1 is not None else q["y"]))
    return kept, unconfirmed


def reading_of(job: dict, points: list[dict], axes: dict, unconfirmed: list[str], reads: int) -> dict:
    """The points as a panel reading of :mod:`scale.figurerows` (series of markers by id)."""
    series: dict[str, dict] = {}
    for p in points:
        s = series.setdefault(p["series"], {"id": p["series"], "kind": "markers", "colour": None,
                                            "legend": p["legend"], "markers": []})
        s["markers"].append({"id": f"{p['series']}.m{len(s['markers']) + 1}", "x": p["x"], "y": p["y"],
                             "u_x": None, "u_y": p["u_y"]})
    note = ("read by eye from the page image" + ("; two independent readings agree" if reads == 2 else
                                                 "; read once, not confirmed by a second reading"))
    return {"pdf_page": job["pdf_page"], "region": job["region"], "raster": True, "axes": axes,
            "series": list(series.values()), "unconfirmed": unconfirmed, "ambiguous": [],
            "evidence": {"kind": "figure", "reading": "vision", "region": job["region"], "note": note}}


def merge(folder: Path, readings: dict[str, dict]) -> dict[str, dict]:
    """Each job's readings (r1, and r2 when present) put on its panel in ``readings``; returns ``readings``."""
    d = Path(folder) / "work" / "figures" / "raster"
    listed = json.loads((d / "jobs.json").read_text()) if (d / "jobs.json").is_file() else []
    for job in listed:
        r1p, r2p = d / f"{job['job']}.r1.txt", d / f"{job['job']}.r2.txt"
        fig = readings.get(job["figure"])
        panel = next((p for p in (fig or {}).get("panels") or [] if p["panel"] == job["panel"]), None)
        if panel is None or not r1p.is_file():
            continue
        r1 = parse(r1p.read_text(encoding="utf-8"))
        r2 = parse(r2p.read_text(encoding="utf-8")) if r2p.is_file() else None
        if r1["none"] is not None:
            panel["nothing_plotted"] = r1["none"]
            continue
        points, unconfirmed = consensus(r1, r2)
        reads = 2 if r2 is not None else 1
        problems = unconfirmed + r1["problems"] + (r2 or {}).get("problems", [])
        letters = sorted({p["panel"] for p in points} | {p["panel"] for p in r1["points"]})
        if job["panel"] or letters in ([], [""]):
            panel["read"] = reading_of(job, points, r1["axes"] or (r2 or {}).get("axes") or {}, problems, reads)
            panel["refused_before"] = panel.pop("refused", None)
            continue
        # one image holding lettered panels the map could not split: a panel entry per letter the reader named
        axes = r1.get("panel_axes") or {}
        at = fig["panels"].index(panel)
        split = [{"panel": L, "region": panel["region"], "refused_before": panel.get("refused"),
                  "read": reading_of(job, [p for p in points if p["panel"] == L], axes.get(L, {}),
                                     [u for u in problems if u.startswith(f"{L} ")], reads)} for L in letters if L]
        fig["panels"][at:at + 1] = split
    return readings


def _content(prompt: str, png: Path, openai: bool) -> list[dict]:
    data = base64.b64encode(png.read_bytes()).decode()
    if openai:
        return [{"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{data}"}}]
    return [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}},
            {"type": "text", "text": prompt}]


def read(folder: Path, model, reads: int = 2, openai: bool = False, workers: int = 4) -> list[str]:
    """Each job read ``reads`` times by ``model`` (messages -> text, with the panel image), each reading on its own
    (the second never sees the first); a reading already written is kept. Returns the readings written."""
    d = Path(folder) / "work" / "figures" / "raster"
    listed = json.loads((d / "jobs.json").read_text()) if (d / "jobs.json").is_file() else []
    todo = [(j, k) for j in listed for k in range(1, reads + 1) if not (d / f"{j['job']}.r{k}.txt").is_file()]

    def one(item):
        j, k = item
        prompt = (d / f"{j['job']}.md").read_text(encoding="utf-8")
        text = model([{"role": "user", "content": _content(prompt, Path(j["png"]), openai)}])
        m = re.search(r"```[^\n]*\n(.*?)(?:```|$)", text, re.S)
        (d / f"{j['job']}.r{k}.txt").write_text(m.group(1) if m else text, encoding="utf-8")
        return f"{j['job']}.r{k}"
    with ThreadPoolExecutor(max(1, workers)) as pool:
        return list(pool.map(one, todo))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scale.rasterfigure", description=__doc__.split("\n\n")[0])
    ap.add_argument("action", choices=["jobs", "read"])
    ap.add_argument("folder", type=Path)
    ap.add_argument("--model", help="a vision-capable model: a Claude model id, or the endpoint's with --base-url")
    ap.add_argument("--base-url")
    ap.add_argument("--key-env")
    ap.add_argument("--reads", type=int, default=2)
    a = ap.parse_args(argv)
    listed = jobs(a.folder, figurerows.read_figures(a.folder))
    if a.action == "jobs":
        print(json.dumps([{k: j[k] for k in ("job", "png", "why")} for j in listed], indent=1))
        return 0
    if not a.model:
        ap.error("read needs --model")
    if a.base_url:
        from .curate_lines import chat_client
        model = chat_client(a.base_url, a.model, os.environ.get(a.key_env) if a.key_env else None)
    else:
        from .ask import messages_client
        model = messages_client(a.model)
    print("\n".join(read(a.folder, model, a.reads, openai=bool(a.base_url))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
