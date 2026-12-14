"""First curation of one source by a fixed sequence of model calls writing lines (no agent loop, no tool calls).

    python -m scale.curate_lines <folder> --model <id> [--base-url <.../v1> --key-env VAR] [--workers 4]
    curate(folder, model)                  # model: any callable messages -> text

Code does the reading and the checking; the model writes lines (:mod:`scale.lines`):

1. **Context, in code.** The page texts as numbered sentences, the document map's tables with numbered rows, a card
   of the schema's labels, properties and links, and the line format with what is not a value
   (``skills/curate-corpus/references/lines.md``).
2. **Registry (one call).** Every record of the source as a record line (id, label, evidence, name and the other
   properties its label requires), under the section that will describe it. It is compiled at once; its problems,
   and a required property it lacks, go back to the model with their lines.
3. **Sections (one call each, in parallel).** Each section writes the properties, values and links of its records
   (:data:`SECTIONS`, named by what a source reports, not by one field's kind of test). The vector figures of the
   document map are read from their drawings first (:mod:`scale.figurerows`); the figures section records their
   points with the point as evidence (``@fig2b:s1.m3``), and the compiler checks each number against the reading. A
   figure the map could not place, a raster figure and a panel that cannot be calibrated are named in the summary
   (``figures_not_read``). Those panels are cropped for a reading by eye (:mod:`scale.rasterfigure`): a figure
   reader model reads each twice on its own (``--figure-reader-model``), or a reader writes the readings before
   the run; a point both readings agree on is cited like a vector point, and the rest is listed as unconfirmed.
4. **Fix (a call per section with problems).** Everything is compiled into one build; each section's problems go back
   with its numbered lines, and the section comes back whole. At most ``fix_rounds`` rounds.
4b. **Completeness (``more_parts`` calls).** Code lists each sentence that prints a number no recorded value cites
   from it; the model writes the lines of those that are facts of this work, fixed in the same rounds.
4c. **Checker (one call per 60 values, another model when given).** It reads each value against the sentences it
   cites and names the wrong ones; each goes back to the section that wrote it, which is fixed once more.
5. **Write, in code.** A section that still has problems, or whose call failed, is left out, and the rest is written
   (:meth:`scale.build.Builder.write`), then checked (``scale source check --derive-links``). Nothing is repaired:
   what is left out, and the check's errors, are in the summary for a person or a later pass.

The lines, each call's messages and answer, and the summary go to ``work/lines/``. The model sees the source's text:
use an endpoint the source's rights allow.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from . import curate, docmap, figurerows, pgraph, rasterfigure
from .build import Builder
from .lines import compile_lines, expand, split_top
from .sentences import numbers

Model = Callable[[list[dict]], str]


class CallFailed(RuntimeError):
    """A model call that gave no answer (an error, or no text): its section is left out and named."""

SECTIONS = {
    "materials": "the chemical species, materials, catalysts (with their components), catalyst samples and their "
                 "preparations, step by step with amounts, temperatures, times and atmospheres as values",
    "characterization": "every characterization of a sample, with the instrument when named and the results it "
                        "reports (as result values with their Variables), and the catalyst states it determines",
    "tests": "every catalytic test the source itself ran, of whatever kind (thermal, electrochemical, photochemical, "
             "plasma), with its reactor or cell, feed, catalyst sample and all its stated conditions",
    "results": "the results of those tests (conversions, selectivities, yields, rates, efficiencies, stabilities) as "
               "result values with their Variables and targets, from the text and cell by cell from the tables",
    "claims": "the source's claims and hypotheses in your own words, each linked to the tests and results that "
              "support it",
    "figures": "the values plotted in the figures read below from their drawings, each on the record it belongs to "
               "(the caption and the legend say which series is which sample or condition), with its figure point "
               "as evidence (`.conditions.x = 45 % @fig2b:s1.m3`, the number as read there); a figure not read is "
               "left out",
}
CARD_LABELS = ["ChemicalSpecies", "Material", "Catalyst", "CatalystSample", "Preparation", "ProcedureStep",
               "Characterization", "CatalystState", "Instrument", "CatalyticTest", "Reactor", "Feed", "Reaction",
               "ElectrochemicalCell", "Electrode", "Electrolyte", "Variable", "Analysis", "Claim", "Hypothesis"]
SECTION = re.compile(r"^##\s*(\w+)\s*$")


# ------------------------------------------------------------------------------------------------ context, in code
def paper_text(builder: Builder) -> str:
    ix = builder.tools.index()
    out = []
    for page in ix.order:
        out.append(f"[page {page}]")
        out += [f"{sid} {ix.get(sid)}" for sid in ix.ids(page)]
    return "\n".join(out)


def tables_text(folder: Path) -> str:
    m = docmap.load(folder) or {}
    out = []
    for t in m.get("tables") or []:
        segs = [s for s in t.get("segments") or [] if (folder / s.get("tsv", "")).is_file()]
        if not segs:
            continue
        rows = [r.split("\t") for s in segs for r in (folder / s["tsv"]).read_text(encoding="utf-8").splitlines()]
        out.append(f"### {t['key']}: {t.get('label') or ''} {t.get('caption') or ''}".rstrip())
        out.append("header: " + " | ".join(rows[0]))
        out += [f"row {k}: " + " | ".join(r) for k, r in enumerate(rows[1:], 1)]
        factors = {c["header"]: c["factor"] for s in segs for c in s.get("column_factors") or []}
        if factors:
            out.append("(a cell written as " + t["key"] + ":<row>:<column> is multiplied by the power of ten its "
                       "header prints: " + "; ".join(f"{h!r} x {f:g}" for h, f in factors.items()) + ")")
    return "\n".join(out) or "(no tables with cells)"


def schema_card(spec: dict, labels: list[str] = CARD_LABELS) -> str:
    names = [x for x in labels if x in spec["nodes"]]
    d = pgraph.describe(spec, names)
    common = spec["common"]["node"].get("required") or []
    out = [f"Every record: {', '.join(common)} (required)."] if common else []
    for name, lab in d["labels"].items():
        desc = (lab.get("description") or "").split(". ")[0]
        req = f" (required: {', '.join(lab['required'])})" if lab.get("required") else ""
        props = "; ".join(f"{k}: {str(v).split(' — ')[0]}" for k, v in (lab.get("properties") or {}).items())
        out.append(f"{name}{req}: {desc}.\n  {props}")
    keep = set(names)
    links = [f"{k}: {sorted(set(e.get('from') or []) & keep)} -> {sorted(set(e.get('to') or []) & keep)}"
             for k, e in sorted(spec["edges"].items())
             if set(e.get("from") or []) & keep and set(e.get("to") or []) & keep]
    return "\n".join(out + ["", "Links (type: from -> to, among these labels):"] + links)


def missing_required(b: Builder, text: str, only: set | None = None) -> list[str]:
    """Each record written by ``text`` (of ``only``, when given) without a property its label requires, named by its
    record line."""
    common = b.spec["common"]["node"].get("required") or []
    first: dict[str, int] = {}
    for ln, line in enumerate(text.splitlines(), 1):
        tok = line.split()
        if len(tok) >= 2 and "/" in tok[0] and re.fullmatch(r"[A-Z]\w*", tok[1]):
            for rid, _ in expand(tok[0]):
                first.setdefault(b.rid(rid), ln)
    out = []
    for rid, n in b.nodes.items():
        if only is not None and rid not in only:
            continue
        need = list(common) + list(b.spec["nodes"].get(n["label"], {}).get("required") or [])
        lack = [k for k in dict.fromkeys(need) if k not in n["props"]]
        if lack:
            out.append(f"line {first.get(rid, 0)}: {rid.rsplit('/', 2)[-2]}/{rid.rsplit('/', 1)[-1]} has no "
                       f"{', '.join(lack)} (required for a {n['label']})")
    return out


def values_of(b: Builder):
    """Every value object the builder holds: (record id, property path, value)."""
    def walk(x, path):
        if isinstance(x, dict):
            if "status" in x and ("value" in x or "lower" in x or "missing_reason" in x or "text" in x):
                yield path, x
                return
            for k, y in x.items():
                if k != "evidence":
                    yield from walk(y, f"{path}.{k}" if path else k)
        elif isinstance(x, list):
            for i, y in enumerate(x):
                yield from walk(y, f"{path}[{i}]")
    for rid, n in b.nodes.items():
        for path, v in walk(n["props"], ""):
            yield rid, path, v


def values_with_sentences(b: Builder):
    """Each value with the sentence ids its evidence cites: (record id, path, value, [sentence id, ...])."""
    for rid, path, v in values_of(b):
        ev = {e.get("id"): e for e in b.nodes[rid]["props"].get("evidence") or [] if isinstance(e, dict)}
        sids = []
        for i in v.get("evidence_ids") or []:
            s = (ev.get(i) or {}).get("sentence")
            if s:
                sids.append(s)
        if sids:
            yield rid, path, v, sids


def _near(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def figurerows_ok() -> bool:
    """Figures are read when the PDF reader (the pdf extra) is installed."""
    return docmap.available()


def rules(repo: Path) -> str:
    f = repo / "skills" / "curate-corpus" / "references" / "lines.md"
    if f.is_file():
        return f.read_text(encoding="utf-8")
    from . import lines
    return lines.__doc__ or ""


def fences(text: str) -> str:
    """The lines of an answer: a fenced block's content when there is one, else the answer."""
    m = re.findall(r"```[^\n]*\n(.*?)```", text, re.S)
    body = "\n".join(m) if m else text
    return "\n".join(x for x in body.splitlines() if not x.strip().startswith("```")).strip()


# ------------------------------------------------------------------------------------------------ the run
class Run:
    def __init__(self, folder: Path, model: Model, repo: Path | None = None, workers: int = 4, fix_rounds: int = 2,
                 checker: Model | None = None, more_parts: int = 3, figure_reader: Model | None = None,
                 figure_reads: int = 2, figure_reader_openai: bool = False):
        self.folder, self.model, self.workers, self.fix_rounds = Path(folder), model, workers, fix_rounds
        self.checker, self.more_parts = checker, more_parts
        b = Builder(self.folder, repo)
        self.repo = b.tools.repo
        self.work = self.folder / "work" / "lines"
        self.work.mkdir(parents=True, exist_ok=True)
        self.system = ("You curate one scientific source into a knowledge graph by writing lines in the format "
                       "below. Write only lines, in one fenced block. Cite sentence ids from the source's text; never "
                       "invent a number, and leave out what the source does not state.\n\n" + rules(self.repo)
                       + "\n\n# Schema\n\n" + schema_card(b.spec))
        self.figures = figurerows.read_figures(self.folder, workers) if figurerows_ok() else {}
        self.raster_jobs: list[dict] = []
        if self.figures:                    # panels the drawing cannot give: cropped, read by eye, then merged
            self.raster_jobs = rasterfigure.jobs(self.folder, self.figures)
            if self.raster_jobs and figure_reader is not None:
                rasterfigure.read(self.folder, figure_reader, figure_reads, openai=figure_reader_openai,
                                  workers=workers)
            rasterfigure.merge(self.folder, self.figures)
        self.context = ("# The source, sentence by sentence\n\n" + paper_text(b) + "\n\n# Its tables\n\n"
                        + tables_text(self.folder) + "\n\n# Its figures, read from their drawings\n\n"
                        + figurerows.summary(self.figures))
        self.calls: list[dict] = []

    def ask(self, label: str, task: str, model: Model | None = None, messages: list[dict] | None = None) -> str:
        messages = messages or [{"role": "system", "content": self.system},
                                {"role": "user", "content": self.context + "\n\n# Your task\n\n" + task}]
        t = time.time()
        try:
            answer = (model or self.model)(messages)
        except Exception as e:                              # noqa: BLE001 - one failed call costs its section
            self.calls.append({"label": label, "seconds": round(time.time() - t, 1), "error": str(e)[:500]})
            raise CallFailed(f"{label}: {e}") from e
        self.calls.append({"label": label, "seconds": round(time.time() - t, 1)})
        (self.work / f"{label}.answer.md").write_text(answer, encoding="utf-8")
        return fences(answer)

    # ---- stage 2: the registry
    def registry(self) -> tuple[str, dict[str, list[str]]]:
        heads = "\n".join(f"## {k}   ({v})" for k, v in SECTIONS.items())
        text = self.ask("registry", "List every record of this source as a record line (<kind>/<name> <Label> @<sentence> "
                        "| name=\"...\"; and the other properties the schema marks required for its label, such as a "
                        "Claim's statement or a Variable's scale), nothing else: no other properties, values or links "
                        "yet. Put each under the section that will describe it, headed by its name:\n" + heads)
        for k in range(self.fix_rounds):
            b = Builder(self.folder, self.repo)
            problems = compile_lines(b, text, self.figures) + missing_required(b, text)
            if not problems:
                break
            text = self.fix("registry", text, problems, k + 1)
        return text, self.owners(text)

    @staticmethod
    def owners(registry: str) -> dict[str, list[str]]:
        own: dict[str, list[str]] = {k: [] for k in SECTIONS}
        sec = None
        for line in registry.splitlines():
            m = SECTION.match(line.strip())
            if m:
                sec = m.group(1) if m.group(1) in SECTIONS else None
            elif sec and line.strip() and not line.strip().startswith("#"):
                own[sec].append(split_top(line.strip(), "|")[0].split("@")[0].split()[0])
        return own

    # ---- stage 3: the sections
    def section(self, name: str, registry: str, own: list[str]) -> str:
        return self.ask(name, f"Section **{name}**: {SECTIONS[name]}.\n\nThe registry (written above these lines, so "
                        "refer to its records by id; a record line of yours repeats its id and label and adds "
                        "properties):\n```\n" + registry + "\n```\nYour records: " + (", ".join(own) or "none listed")
                        + ". Write their properties, values and links, and any record of this section the registry "
                        "missed. Do not write again a property the registry gave (a record line of yours that repeats "
                        "a registry record gives only new properties), nor one another section writes.")

    # ---- stage 4: fixes
    def fix(self, name: str, text: str, problems: list[str], round_: int) -> str:
        numbered = "\n".join(f"{k:>4}  {line}" for k, line in enumerate(text.splitlines(), 1))
        return self.ask(f"{name}.fix{round_}", f"Your lines for **{name}** (numbered):\n```\n{numbered}\n```\nThey have "
                        "these problems, each naming its line:\n" + "\n".join(f"- {p}" for p in problems)
                        + "\n\nWrite the whole section again, without the line numbers, with every problem fixed. "
                          "A property 'written twice with two values' was given already (by the registry or another "
                          "line): keep one value, and leave it out of a line that repeats a record. Where a value is "
                          "not in the source, leave the line out rather than guess.")

    def compile_all(self, registry: str, texts: dict[str, str]) -> tuple[Builder, dict[str, list[str]]]:
        b = Builder(self.folder, self.repo)
        out = {"registry": compile_lines(b, registry, self.figures)}
        self.made: dict[int, str] = {id(v): "registry" for _, _, v in values_of(b)}
        for name, text in texts.items():                 # each section starts with no current record
            before = set(b.nodes)
            out[name] = compile_lines(b, text, self.figures)
            out[name] += missing_required(b, text, set(b.nodes) - before)   # records this section made
            for _, _, v in values_of(b):                  # the values this section wrote
                self.made.setdefault(id(v), name)
        return b, out

    def _tried(self, fn, *args):
        try:
            return fn(*args)
        except CallFailed as e:
            return e

    def settle(self, registry: str, texts: dict[str, str], only=None) -> dict[str, list[str]]:
        """Fix rounds: compile, and send each section with problems (of ``only``, when given) back; ``texts`` is
        updated in place. Returns the last problems."""
        for k in range(self.fix_rounds + 1):
            _, problems = self.compile_all(registry, texts)
            bad = [s for s in texts if problems[s] and (only is None or s in only)]
            if not bad or k == self.fix_rounds:
                return problems
            with ThreadPoolExecutor(self.workers) as pool:
                fixed = pool.map(lambda s: self._tried(self.fix, s, texts[s], problems[s], k + 1), bad)
            texts.update((s, t) for s, t in zip(bad, fixed) if not isinstance(t, CallFailed))
        return problems

    # ---- stage 5: completeness
    def uncited(self, b: Builder) -> list[str]:
        """Each sentence with a number that no value cites from it: ``<sid> <sentence> || not cited: <numbers>``. A
        sentence whose uncited numbers are all distinctive (a decimal, or 100 and up) and cited from another sentence
        is taken for a repeat."""
        ix = b.tools.index()
        cited: dict[str, set] = {}
        everywhere: set = set()
        for _, _, v, sids in values_with_sentences(b):
            nums = {float(x) for x in (v.get("value"), v.get("lower"), v.get("upper")) if isinstance(x, (int, float))}
            everywhere |= nums
            for sid in sids:
                cited.setdefault(sid, set()).update(nums)
        out = []
        for page in ix.order:
            for sid in ix.ids(page):
                text = ix.get(sid)
                left = []
                for _, _, vals in numbers(text):
                    if not any(_near(x, y) for x in vals for y in cited.get(sid, ())):
                        left.append(sorted(vals, key=abs)[0])
                left = list(dict.fromkeys(left))
                if left and not all(any(_near(x, y) for y in everywhere) and (x != int(x) or abs(x) >= 100)
                                    for x in left):
                    out.append(f"{sid} {text} || not cited: " + ", ".join(f"{x:g}" for x in left))
        return out

    def more(self, registry: str, texts: dict[str, str], b: Builder) -> dict[str, str]:
        lines = self.uncited(b)
        if not lines or self.more_parts < 1:
            return {}
        k = max(1, -(-len(lines) // self.more_parts))
        groups = [lines[i:i + k] for i in range(0, len(lines), k)]
        built = "\n".join(f"{rid.rsplit('/', 2)[-2]}/{rid.rsplit('/', 1)[-1]} {n['label']} | "
                          f"{str(n['props'].get('name', ''))[:60]}" for rid, n in b.nodes.items())

        def one(gi):
            return self.ask(f"more{gi + 1}", "The records built so far (id Label | name):\n```\n" + built + "\n```\n"
                            "These sentences print numbers that no recorded value cites yet:\n" + "\n".join(groups[gi])
                            + "\n\nCompleteness: for each listed number that is a fact of THIS work (a condition, an "
                            "amount, a composition, a setting, a count, a result), write its lines: `USE <record>` and "
                            "`.<property> = <value> @<sentence>`, or a new record when none fits. Skip the rest: "
                            "values of cited work, dates, reference and equation numbers, figure axis text, numbers "
                            "inside names. Write nothing for a sentence that has no such fact.")
        with ThreadPoolExecutor(self.workers) as pool:
            got = list(pool.map(lambda gi: self._tried(one, gi), range(len(groups))))
        return {f"more{gi + 1}": t for gi, t in enumerate(got) if not isinstance(t, CallFailed)}

    # ---- stage 6: the checker
    def check_values(self, b: Builder) -> dict[str, list[str]]:
        """The checker reads each value against the sentences it cites; returns {section: [problems]}."""
        ix = b.tools.index()
        items = []
        for rid, path, v, sids in values_with_sentences(b):
            if v.get("value") is None and v.get("lower") is None:
                continue
            quote = " / ".join(ix.span(s)[1] for s in sids)
            shown = v.get("value") if v.get("value") is not None else f"{v.get('lower')}..{v.get('upper')}"
            items.append((self.made.get(id(v), "registry"), rid, path,
                          f"[{rid.rsplit('/', 2)[-2]}/{rid.rsplit('/', 1)[-1]} | {b.nodes[rid]['props'].get('name', '')}]"
                          f" {path} = {shown} {v.get('unit', '')} <- \"{quote[:400]}\""))
        chunks = [items[i:i + 60] for i in range(0, len(items), 60)]
        system = ("You check curated values against the source's sentences. For each numbered line: does the sentence "
                  "state this number, in this unit, for this record and property (the right sample, condition, "
                  "product, quantity)? Report ONLY the wrong lines, one per line: `<n>: WRONG <short reason>`. "
                  "Equivalent notation is fine. If none is wrong, answer `none`.")

        def one(ci):
            text = "\n".join(f"{i}. {it[3]}" for i, it in enumerate(chunks[ci]))
            ans = self.ask(f"check{ci + 1}", "", model=self.checker,
                           messages=[{"role": "system", "content": system}, {"role": "user", "content": text}])
            bad = []
            for ln in ans.splitlines():
                m = re.match(r"^\s*(\d+)\s*[:.)-]\s*WRONG\b\s*(.*)", ln)
                if m and int(m.group(1)) < len(chunks[ci]):
                    bad.append((chunks[ci][int(m.group(1))], m.group(2).strip()))
            return bad
        with ThreadPoolExecutor(self.workers) as pool:
            got = list(pool.map(lambda ci: self._tried(one, ci), range(len(chunks))))
        out: dict[str, list[str]] = {}
        for res in got:
            for (sec, rid, path, line), why in ([] if isinstance(res, CallFailed) else res):
                out.setdefault(sec, []).append(f"value check: {line.split(' <- ')[0]}: {why or 'wrong'}")
        self.checked = {"values": len(items), "flagged": sum(len(v) for v in out.values()),
                        "failed_calls": sum(isinstance(r, CallFailed) for r in got)}
        return out

    def run(self) -> dict:
        try:
            registry, own = self.registry()
        except CallFailed as e:                          # no registry, nothing to build on
            return self._summary({"failed": {"registry": str(e)}, "left_out": {}, "written": False})
        (self.work / "registry.lines").write_text(registry, encoding="utf-8")
        with ThreadPoolExecutor(self.workers) as pool:
            got = dict(zip(SECTIONS, pool.map(lambda s: self._tried(self.section, s, registry, own[s]), SECTIONS)))
        failed = {s: str(t) for s, t in got.items() if isinstance(t, CallFailed)}
        texts = {s: t for s, t in got.items() if s not in failed}
        problems = self.settle(registry, texts)
        if self.more_parts:                              # numbers no value cites yet
            b, _ = self.compile_all(registry, {s: t for s, t in texts.items() if not problems[s]})
            added = self.more(registry, texts, b)
            texts.update(added)
            problems = self.settle(registry, texts, only=set(added))
        flagged: dict[str, list[str]] = {}
        if self.checker is not None:                     # a second reading of every value against its sentence
            b, _ = self.compile_all(registry, {s: t for s, t in texts.items() if not problems[s]})
            flagged = self.check_values(b)
            redo = [s for s in flagged if s in texts]
            with ThreadPoolExecutor(self.workers) as pool:
                fixed = pool.map(lambda s: self._tried(self.fix, s, texts[s], flagged[s], "c"), redo)
            texts.update((s, t) for s, t in zip(redo, fixed) if not isinstance(t, CallFailed))
            problems = self.settle(registry, texts, only=set(redo))
        left_out = {s: problems[s] for s in texts if problems[s]}
        kept = {s: t for s, t in texts.items() if s not in left_out}
        for s, t in texts.items():
            (self.work / f"{s}.lines").write_text(t, encoding="utf-8")
        b, final = self.compile_all(registry, kept)
        nodes, links = b.records()
        summary: dict = {"failed": failed, "left_out": left_out, "registry_problems": final["registry"],
                         "records": len(nodes), "links": len(links), "written": False,
                         "raster_panels": {"jobs": len(self.raster_jobs),
                                           "read": sum(1 for r in self.figures.values() for p in r["panels"]
                                                       if p.get("read", {}).get("raster")),
                                           "unconfirmed": {f"{k}{p['panel']}": p["read"]["unconfirmed"]
                                                           for k, r in self.figures.items() for p in r["panels"]
                                                           if p.get("read", {}).get("unconfirmed")}},
                         "figures_not_read": {k: r.get("not_read") or [f"{k}{p['panel']}: {p['refused'][:120]}"
                                                                      for p in r["panels"] if "refused" in p]
                                              for k, r in self.figures.items()
                                              if r.get("not_read") or any("refused" in p for p in r["panels"])},
                         "value_check": {**getattr(self, "checked", {}), "items": flagged} if self.checker else None}
        if not any(final.values()) and nodes:
            b.write()
            summary["written"] = True
            chk = curate.check(self.folder, self.repo, derive_links=True)
            summary["check_errors"] = chk.get("errors") or []
        return self._summary(summary)

    def _summary(self, summary: dict) -> dict:
        summary["calls"] = self.calls
        (self.work / "summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
        return summary


def curate_folder(folder: Path, model: Model, repo: Path | None = None, workers: int = 4, fix_rounds: int = 2,
                  checker: Model | None = None, more_parts: int = 3, figure_reader: Model | None = None,
                  figure_reads: int = 2, figure_reader_openai: bool = False) -> dict:
    """Curate one folder (see the module docstring); returns the summary also written to work/lines/summary.json.
    ``checker``: the model of the second reading (None: no value check); ``more_parts``: the completeness calls (0:
    none); ``figure_reader``: a vision-capable model that reads the raster panels ``figure_reads`` times each (None:
    only readings already in work/figures/raster/ are used)."""
    return Run(folder, model, repo, workers, fix_rounds, checker, more_parts, figure_reader, figure_reads,
               figure_reader_openai).run()


# ------------------------------------------------------------------------------------------------ models
def chat_client(base_url: str, model: str, key: str | None, max_tokens: int = 32000, timeout: int = 600,
                tries: int = 3, extra: dict | None = None) -> Model:
    """An OpenAI-compatible chat endpoint (``<base_url>/chat/completions``), streamed so that a long answer is not cut
    by a proxy's limit on buffered answers; a 5xx or a dropped stream is tried again. ``extra``: fields the endpoint
    takes beside the standard ones (``{"chat_template_kwargs": {"reasoning_effort": "low"}}``). An answer with no text
    (a model that spent ``max_tokens`` reasoning) is an error, never an empty answer. The key is never logged."""
    url = base_url.rstrip("/") + "/chat/completions"

    def once(messages: list[dict]) -> str:
        body = json.dumps({"model": model, "messages": messages, "max_tokens": max_tokens, "stream": True,
                           **(extra or {})}).encode()
        req = urllib.request.Request(url, body, {"Content-Type": "application/json", "Accept": "text/event-stream",
                                                 **({"Authorization": f"Bearer {key}"} if key else {})})
        parts, done, finish = [], False, None
        with urllib.request.urlopen(req, timeout=timeout) as r:
            for raw in r:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    done = True
                    break
                for choice in json.loads(data).get("choices") or []:
                    parts.append((choice.get("delta") or {}).get("content") or "")
                    finish = choice.get("finish_reason") or finish
                    done = done or finish is not None
        if not done:
            raise ConnectionError("the stream ended before the answer did")
        text = "".join(parts)
        if not text.strip():
            raise RuntimeError(f"{model} gave no text (finish_reason {finish}): at max_tokens={max_tokens} it may "
                               "have spent the answer reasoning; lower its reasoning effort")
        return text

    def call(messages: list[dict]) -> str:
        for k in range(tries):
            try:
                return once(messages)
            except urllib.error.HTTPError as e:
                if e.code < 500 or k == tries - 1:
                    raise RuntimeError(f"{url}: HTTP {e.code}: {e.read()[:300]!r}") from None
            except (ConnectionError, TimeoutError, urllib.error.URLError):
                if k == tries - 1:
                    raise
            time.sleep(10 * (k + 1))
        raise AssertionError("unreachable")
    return call


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scale.curate_lines", description=__doc__.split("\n\n")[0])
    ap.add_argument("folder", type=Path)
    ap.add_argument("--model", required=True, help="a Claude model id, or the endpoint's model id with --base-url")
    ap.add_argument("--base-url", help="an OpenAI-compatible endpoint (…/v1) instead of the Messages API")
    ap.add_argument("--key-env", help="the environment variable holding the endpoint's key")
    ap.add_argument("--extra", default="{}", help="JSON fields for the endpoint, such as "
                    "'{\"chat_template_kwargs\": {\"reasoning_effort\": \"low\"}}'")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--fix-rounds", type=int, default=2)
    ap.add_argument("--checker-model", help="the model that reads every value against its sentence (same endpoint); "
                    "none: no value check")
    ap.add_argument("--checker-extra", default="{}", help="JSON fields for the checker's requests")
    ap.add_argument("--more-parts", type=int, default=3, help="completeness calls (0: none)")
    ap.add_argument("--figure-reader-model", help="a vision-capable model that reads raster figure panels (same "
                    "endpoint); none: only readings already written in work/figures/raster/ are used")
    ap.add_argument("--figure-reader-extra", default="{}", help="JSON fields for the figure reader's requests")
    ap.add_argument("--figure-reads", type=int, default=2, help="independent readings of each raster panel")
    a = ap.parse_args(argv)

    def client(name, extra):
        if a.base_url:
            return chat_client(a.base_url, name, os.environ.get(a.key_env) if a.key_env else None,
                               extra=json.loads(extra))
        from .ask import messages_client
        return messages_client(name)
    model = client(a.model, a.extra)
    checker = client(a.checker_model, a.checker_extra) if a.checker_model else None
    reader = client(a.figure_reader_model, a.figure_reader_extra) if a.figure_reader_model else None
    s = curate_folder(a.folder, model, workers=a.workers, fix_rounds=a.fix_rounds, checker=checker,
                      more_parts=a.more_parts, figure_reader=reader, figure_reads=a.figure_reads,
                      figure_reader_openai=bool(a.base_url))
    print(json.dumps({k: v for k, v in s.items() if k != "calls"}, indent=1, default=str))
    return 0 if s["written"] and not s.get("check_errors") and not s["left_out"] and not s["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
