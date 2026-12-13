- **Completeness and checker passes for the fixed-call curation (tools; no schema change).** `python -m
  scale.curate_lines` now lists each sentence that prints a number no recorded value cites and asks the model for the
  lines of those that are facts of the work (`--more-parts`), and, with `--checker-model`, has a second model read
  every value against the sentences it cites; a value read as wrong goes back to the section that wrote it with the
  reason. The summary records how many values were read and which were flagged.
