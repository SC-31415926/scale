- **A graph made in the explorer is named by its paper's title, not its file's name (site, tools; no schema change).**
  Add a source filled a new graph's title with the PDF's file name (`s41467-024-54590-7`). It now takes the title the
  PDF states when its first pages print it, else Crossref's for its DOI, else the one curation reads from the title
  page; a batch reads "and N more", and a title the reader typed is kept. A curated graph takes its Source's title
  before the model's short one. Crossref titles with markup (`CO<sub>2</sub>`) are read without it, so a paper with
  one is confirmed by its DOI, and a subscript no longer stands apart from its formula.
- **Add a source takes papers and graphs, no longer data tables (site; no schema change).** A CSV or Excel file is
  refused with the command that adds it, `scale add-source FILE --into graph.json`, whose mappings and checks stay.
- **Add a source no longer has a DOI box (site; no schema change).** A page cannot download a paper from its publisher, so
  every DOI typed there was skipped, leaving an empty graph. Drop the PDF: its DOI is read from its first pages.
  `scale add-source DOI` stays on the command line.
