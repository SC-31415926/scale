- **Curating a paper with no DOI no longer fails its check over its authors (tools; no schema change).** The curation
  asked the model to add the authors to the Source record and accepted them, though the schema declares no such property
  there, so the graph's check failed. The model now fills only what the schema declares: DOI, title, year, journal,
  identifiers and publication date.
