"""A plan's leading edge steps run by GRAPH (graphquery): the same answer as SCALE's own engine, field for field, on
the competency questions and on chains over every link type of the committed graphs; which steps GRAPH takes; and
SCALE's engine wherever GRAPH is not installed, is turned off or cannot complete a request."""

import copy
import json

import pytest

from conftest import CATALYSIS, REPO
from scale import graphquery, layout, pgraph, pgraph_query
from scale.util import load_doc, load_yaml

_SPECS: dict = {}


def _spec(doc: dict) -> dict:
    v = doc["graph"]["schema_version"]
    if v not in _SPECS:
        _SPECS[v] = pgraph.load_spec(pgraph.spec_for(REPO, v, None, doc))
    return _SPECS[v]


def _both(monkeypatch, doc: dict, spec: dict, plan: dict, g=None) -> tuple[str, str]:
    """The plan's whole result on SCALE's engine and on GRAPH's, as JSON (keys in their order)."""
    out = []
    for engine in ("scale", "graph"):
        monkeypatch.setenv("SCALE_QUERY_ENGINE", engine)
        try:
            res = pgraph_query.run(doc, spec, copy.deepcopy(plan), graph=g)
        except Exception as e:              # the same error on both engines is the same answer
            res = {"error": type(e).__name__, "message": str(e)}
        out.append(json.dumps(res, default=str))
    return out[0], out[1]


def _variants(plan: dict):
    """The plan, then its last step optional, its first step's link named, and its first step in both directions."""
    yield plan
    if plan.get("steps"):
        for change in (lambda p: p["steps"][-1].update(optional=True), lambda p: p["steps"][0].update(edge_as="e0"),
                       lambda p: p["steps"][0].update(direction="both")):
            p = copy.deepcopy(plan)
            change(p)
            yield p


def _chains(doc: dict, spec: dict) -> list[dict]:
    """Every one-step chain over the link types a document uses, both ways and through the type each one specializes,
    matched by the labels at their ends, and every two-step chain that starts with an outgoing one."""
    label = {n["id"]: n["label"] for n in doc["nodes"]}
    seen, plans, out_of = set(), [], {}
    for e in doc["links"]:
        out_of.setdefault(label[e["source"]], set()).add((e["type"], label[e["target"]]))
    for e in sorted(doc["links"], key=lambda e: e["id"]):
        parent = (spec["edges"].get(e["type"]) or {}).get("specializes")
        for edge in [e["type"]] + ([parent] if parent else []):
            for direction, start, end in (("out", e["source"], e["target"]), ("in", e["target"], e["source"])):
                key = (edge, direction, label[start], label[end])
                if key in seen:
                    continue
                seen.add(key)
                step = {"from": "x", "edge": edge, "direction": direction, "to": label[end], "as": "y"}
                plans.append({"match": {"label": label[start], "as": "x"}, "steps": [step], "evidence": True})
                if direction == "out":
                    for edge2, to2 in sorted(out_of.get(label[end], ())):
                        plans.append({"match": {"label": label[start], "as": "x"}, "evidence": True,
                                      "steps": [step, {"from": "y", "edge": edge2, "to": to2, "as": "z"}]})
    return plans


@pytest.fixture(autouse=True)
def _installed():
    if not graphquery.available():
        pytest.skip("graph-runtime-sci is not installed at the pinned version")


def test_the_competency_questions_answer_the_same_on_both_engines(monkeypatch):
    ran, n = [], 0
    real = graphquery.run_steps
    monkeypatch.setattr(graphquery, "run_steps", lambda *a, **k: ran.append(1) or real(*a, **k))
    for path in sorted((CATALYSIS / "competency").glob("cq-*.yaml")):
        q = load_yaml(path)
        for rel in q.get("documents") or []:
            doc = load_doc(CATALYSIS / rel)
            spec = _spec(doc)
            g = pgraph_query.Graph(doc, spec)
            for plan in _variants(q["plan"]):
                a, b = _both(monkeypatch, doc, spec, plan, g)
                assert a == b, f"{path.stem} on {rel}: {json.dumps(plan)}"
                n += 1
    assert n and ran, "GRAPH ran some of the competency questions' steps"


@pytest.mark.parametrize("name", sorted(p.name for p in (REPO / layout.GRAPHS).iterdir() if p.is_dir()))
def test_chains_over_every_link_type_answer_the_same_on_both_engines(monkeypatch, name):
    doc = load_doc(REPO / layout.GRAPHS / name)
    spec = _spec(doc)
    g = pgraph_query.Graph(doc, spec)
    plans = _chains(doc, spec)
    for plan in plans[:: max(1, len(plans) // 120)]:       # about 120 chains a graph, spread over its link types
        for p in _variants(plan):
            a, b = _both(monkeypatch, doc, spec, p, g)
            assert a == b, json.dumps(p)


def _example():
    doc = load_doc(CATALYSIS / layout.DOMAIN_EXAMPLES / "scale-catal/example.json")
    return doc, _spec(doc)


def _plan(doc: dict) -> dict:
    """Two steps from a test: its catalyst sample, then (optional) whatever that sample links to."""
    test = next(n for n in doc["nodes"] if n["label"] == "CatalyticTest")
    e = next(e for e in doc["links"] if test["id"] in (e["source"], e["target"]))
    out = e["source"] == test["id"]
    return {"match": {"label": "CatalyticTest", "as": "t"},
            "steps": [{"from": "t", "edge": e["type"], "direction": "out" if out else "in", "as": "x"},
                      {"from": "x", "edge": e["type"], "direction": "both", "as": "y", "optional": True}]}


def test_which_leading_steps_graph_runs():
    step = {"from": "a", "edge": "uses", "as": "b"}
    assert graphquery.eligible([step, {**step, "from": "b", "as": "c"}], "a") == 2
    assert graphquery.eligible([step, {**step, "from": "b", "as": "c", "where": {"name": "x"}}], "a") == 1
    assert graphquery.eligible([{**step, "hops": [1, 3]}], "a") == 0
    assert graphquery.eligible([step, {**step, "from": "b", "as": "a"}], "a") == 1        # a join: SCALE's
    opt = {**step, "optional": True}
    assert graphquery.eligible([opt, {**step, "from": "b", "as": "c"}], "a") == 1         # required after optional
    assert graphquery.eligible([opt, {**step, "from": "b", "as": "c", "optional": True}], "a") == 2


def test_scale_query_engine_scale_never_asks_graph(monkeypatch):
    doc, spec = _example()
    called = []
    monkeypatch.setattr(graphquery, "run_steps", lambda *a, **k: called.append(1))
    monkeypatch.setenv("SCALE_QUERY_ENGINE", "scale")
    pgraph_query.run(doc, spec, _plan(doc))
    assert not called
    monkeypatch.setenv("SCALE_QUERY_ENGINE", "graph")
    pgraph_query.run(doc, spec, _plan(doc))
    assert called


def test_without_graph_or_past_its_limits_scale_runs_the_steps_with_the_same_answer(monkeypatch):
    doc, spec = _example()
    a, b = _both(monkeypatch, doc, spec, _plan(doc))
    assert a == b
    monkeypatch.setattr(graphquery, "available", lambda: False)
    assert _both(monkeypatch, doc, spec, _plan(doc))[1] == a
    monkeypatch.undo()
    monkeypatch.setattr(graphquery, "LIMITS", {"max_results": 0, "max_expansions": 10**10})   # GRAPH interrupted
    assert _both(monkeypatch, doc, spec, _plan(doc))[1] == a


def test_a_document_graph_cannot_project_is_answered_by_scale(monkeypatch):
    doc, spec = _example()
    doc = copy.deepcopy(doc)
    doc["links"].append(dict(doc["links"][0]))         # a link id used twice: GRAPH refuses to project it
    a, b = _both(monkeypatch, doc, spec, _plan(doc))
    assert a == b and '"error"' not in b[:20]
