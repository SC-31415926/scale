- **First curation by a fixed sequence of model calls (tools; no schema change).** `python -m scale.curate_lines
  <folder> --model <id>` curates one source without an agent loop: code gives the model the page texts as numbered
  sentences, the tables with numbered rows, a card of the schema and the line format; the model writes a registry of
  the source's records, then the lines of each section (materials, characterization, tests, results, claims) in
  parallel. Each section's problems go back to the model with its numbered lines; a section still wrong after two
  rounds is left out and named in `work/lines/summary.json`, and the rest is written and checked. The sections and
  prompts name tests by what a source did, of whatever kind.
