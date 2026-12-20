- **A graph contributed from the graph explorer folds into catal-commons again (data and tools; no schema change).**
  catal-commons stayed at schema 0.8.4 while the schema moved to 0.8.7, and the intake folds a graph only into a
  folder at its version or newer, so every contribution curated under the current schema was refused. The commons is
  upgraded to 0.8.7 (`scale graph upgrade`, ids and records unchanged); a test now holds it at the current version,
  and `scale schema bump` repins it with an additive change (a breaking change's bump says to upgrade it after the
  rewrite rule).
- **A contribution's own pull request passes its checks (tools; no schema change).** It adds
  `graphs/catal-commons/incoming/<name>.json` and nothing else, so its source has no entry in `rights.yaml` until the
  intake folds it in, and the copyright check and `scale guard` failed on it, which led contributors to edit
  `rights.yaml`, which the intake refuses. A graph waiting in `incoming/` now needs no entry; its sources are held to
  what the intake applies, in copyright with no quote kept, so a graph that keeps a quote of its source still fails.
