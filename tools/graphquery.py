"""The structural steps of a query plan run by GRAPH (``graph-runtime-sci``; :mod:`graphcompute`), with the same rows,
order and stages as :mod:`pgraph_query`'s own engine.

A plan's leading edge steps (after its match) are a tree pattern: follow a link type (and the types that specialize
it) in a direction to a record of a label, optionally, naming the link. GRAPH matches the pattern on the document's
projection (one per :class:`pgraph_query.Graph`, built when first needed) in one ``pattern`` request, and this module
hands its rows back in the form :func:`pgraph_query.run` builds them, so every later step, filter, rule, ranking and
the answer itself stay SCALE's (docs/querying.md, "How plans are run").

* **Which steps.** The longest run of leading steps that each follow one link (no ``hops``), carry no filter
  (``where``, ``edge_where``), bind a new variable (no join on one already bound), and, when they start from a variable
  an optional step binds, are optional themselves (GRAPH keeps a row an unmatched optional part leaves unbound; SCALE
  would drop it on a required step). The steps after that run stay SCALE's, on the rows GRAPH gives.
* **The match.** SCALE's: its candidates and the filters on them run first. GRAPH matches the label when the match
  kept every record of it, and otherwise the records it kept, so it starts where SCALE's steps would.
* **The same answer.** The rows are SCALE's, in SCALE's order: matched records by id, then each step's links by id (a
  step in both directions sorted so, since GRAPH lists a record's outgoing links before its incoming ones). Each step's
  stage counts what SCALE's does, from GRAPH's prefix counts (``prefixes``): ``rows_out``, the rows of the pattern up
  to that step, and for an optional step ``unbound``, the rows it leaves unbound.
* **When it runs.** Wherever the pinned runtime is installed (``SCALE_QUERY_ENGINE``: ``graph``, the default, or
  ``scale`` for SCALE's own expansion everywhere). Without it, or when GRAPH cannot complete a request (a limit), the
  steps run on SCALE's engine, with the same answer; so do they for a document GRAPH cannot project (a link without
  an id or type, an id used twice), which SCALE's engine reads as it always did.
"""

from __future__ import annotations

import os

ENGINES = ("graph", "scale")
STEP_KEYS = frozenset({"from", "edge", "direction", "to", "as", "optional", "edge_as"})   # what a GRAPH step may say
DIRECTION = {"out": ("forward",), "in": ("reverse",), "both": ("forward", "reverse")}
LIMITS = {"max_results": 10**8, "max_expansions": 10**10}


def engine() -> str:
    """The engine a plan's steps run on: ``SCALE_QUERY_ENGINE`` (graph or scale), graph by default."""
    e = (os.environ.get("SCALE_QUERY_ENGINE") or "graph").strip().lower()
    return e if e in ENGINES else "graph"


def available() -> bool:
    """Whether the pinned GRAPH runtime is installed here."""
    from . import graphcompute
    try:
        graphcompute.runtime()
    except Exception:                       # not installed, or another version: SCALE's engine
        return False
    return True


def wanted() -> bool:
    """Whether a plan's steps run on GRAPH: unless ``SCALE_QUERY_ENGINE=scale``, wherever the runtime is installed."""
    return engine() == "graph" and available()


def eligible(steps: list[dict], root: str) -> int:
    """How many of the plan's leading steps GRAPH runs (0: none)."""
    from .pgraph_query import hops_of, step_kind
    bound, optional_vars, n = {root}, set(), 0
    for st in steps:
        if not isinstance(st, dict) or step_kind(st) != "edge" or set(st) - STEP_KEYS or hops_of(st) is not None:
            break
        src, var = st.get("from", root), st.get("as")
        if not isinstance(var, str) or var in bound or src not in bound \
                or st.get("direction", "out") not in DIRECTION:
            break
        if src in optional_vars and not st.get("optional"):
            break                           # a required step from an optional variable: SCALE drops the row
        if st.get("edge_as") in bound:
            break
        bound.add(var)
        if st.get("edge_as"):
            bound.add(st["edge_as"])
        if st.get("optional") or src in optional_vars:
            optional_vars.add(var)
        n += 1
    return n


def _request(root: str, match: dict, steps: list[dict]) -> dict:
    from .pgraph_query import edge_names
    out = []
    for st in steps:
        dirs = DIRECTION[st.get("direction", "out")]
        out.append({"from": st.get("from", root), "var": st["as"],
                    "scope": [[t, d] for t in dict.fromkeys(edge_names(st)) for d in dirs],
                    "node_types": [st["to"]] if st.get("to") else None, "edge_var": st.get("edge_as"),
                    "optional": bool(st.get("optional"))})
    return {"operation": "pattern", "match": {"var": root, **match}, "steps": out, "answer": "table", "prefixes": True,
            "limits": LIMITS}


def run_steps(g, root: str, rows: list[dict], steps: list[dict], label: str | None = None) -> tuple[list[dict], list[dict]] | None:
    """The rows after ``steps`` (each one GRAPH may run: :func:`eligible`) from the rows the match kept, and the stage
    of each step, as :func:`pgraph_query.run` makes them; None when GRAPH cannot answer (the caller runs the steps).
    ``label``: the match's label when the match kept every record of it (GRAPH then matches the label, which a request
    states in a few bytes, instead of naming each record)."""
    from . import graphcompute
    from .pgraph_query import edge_names
    gr = graphcompute.runtime()
    try:
        prep = g.prepared
    except Exception:                       # a document GRAPH cannot project (a link without an id, an id used
        return None                         # twice): SCALE's engine runs the steps, as it always did
    by_root = {r[root]: r for r in rows}
    if len(by_root) != len(rows):
        return None                         # the match never binds a record twice; anything else is SCALE's to run
    req = _request(root, {"node_types": [label]} if label else {"nodes": list(by_root)}, steps)
    try:
        res = gr.execute(prep.projection, {**req, "projection": prep.projection.identity})
    except Exception:                       # execute reports a request's problems in its result; anything else is
        return None                         # GRAPH's, and SCALE's engine answers
    if res.status != gr.COMPLETED:
        return None
    table, prefixes = res.answer.get("table"), res.answer.get("prefixes")
    if table is None or prefixes is None or len(prefixes) != len(steps) or res.answer["count"] != res.answer["total"]:
        return None
    stages, before = [], len(rows)
    for st, pre in zip(steps, prefixes):
        stage = {"kind": "step", "edge": "|".join(edge_names(st)), "direction": st.get("direction", "out"),
                 "from": st.get("from", root), "to": st.get("to"), "as": st["as"], "rows_in": before,
                 "rows_out": pre["total"]}
        if st.get("optional"):
            stage.update(optional=True, unbound=pre["unbound"])
        stages.append(stage)
        before = pre["total"]
    roots = table["nodes"][root]
    vars_ = [st["as"] for st in steps]
    cols = [table["nodes"][v] for v in vars_]
    links = table["links"]
    order = range(len(roots))
    if any(st.get("direction") == "both" for st in steps):
        # SCALE takes a record's links by id whichever way they point; GRAPH takes the outgoing ones first. Every
        # other order is the same (matched records, then the steps in order), so the rows sort into SCALE's. A step
        # unbound has no sibling, so its place holder never meets a link id.
        order = sorted(order, key=lambda i: (roots[i], *(col[i] or "" for col in links)))
    named = [(st["edge_as"], links[j]) for j, st in enumerate(steps) if st.get("edge_as")]
    out = []
    for i in order:
        base = by_root[roots[i]]
        row = {**base, "_links": base["_links"] + [col[i] for col in links if col[i] is not None],
               "_cmp": dict(base["_cmp"]), "_bound": dict(base["_bound"])}   # each row its own, as SCALE's steps make them
        if named:
            bound = {e: col[i] for e, col in named if col[i] is not None}
            if bound:
                row["_edges"] = {**base["_edges"], **bound}
        for v, col in zip(vars_, cols):
            row[v] = col[i]
        out.append(row)
    return out, stages
