- **GRAPH 0.4.0 (tools; no schema change).** `graph-runtime-sci` is pinned to 0.4.0, still contract
  `graph-runtime/v0.3`: query plans answer as before. GRAPH's release notes say that a regular-path request with a long
  starred alternation runs in time linear in its moves and that `verify_result` reads a path certificate hop by hop.
  Every GRAPH `result_id` changes, because a result names the runtime version that produced it; one saved under 0.3.0
  does not match a rerun.
