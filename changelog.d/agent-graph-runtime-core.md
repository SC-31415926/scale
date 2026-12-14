- **Query plans run their leading edge steps on GRAPH, with the same answer (tools; no schema change).** A plan's
  first steps that each follow one link type to a new variable (out, in or both, optional or not, the link named or
  not) are matched by `graph-runtime-sci` as one tree pattern on the document's projection, in one request that returns
  the rows as columns and each step's counts; the rows, their order and the stages are those SCALE's own expansion
  makes, and every later step, filter, rule, comparison, evidence item and the result stay SCALE's
  (`tools/graphquery.py`; docs/querying.md, "How plans are run"). GRAPH is the default wherever the pinned runtime is
  installed; `SCALE_QUERY_ENGINE=scale` runs every step on SCALE's engine, which also takes over when GRAPH is missing
  or cannot complete a request. `graph-runtime-sci` is pinned to 0.4.0 (contract `graph-runtime/v0.3`, which adds a
  pattern's prefix counts and its rows as a table).
