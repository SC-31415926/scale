- **A graph made in the explorer is named by its paper's title, not its file's name (site, tools; no schema change).**
  Add a source filled a new graph's title with the PDF's file name (`s41467-024-54590-7`). It now takes the title the
  PDF states when its first pages print it, else Crossref's for its DOI, else the one curation reads from the title
  page; a batch reads "and N more", and a title the reader typed is kept. A curated graph takes its Source's title
  before the model's short one. Crossref titles with markup (`CO<sub>2</sub>`) are read without it, so a paper with
  one is confirmed by its DOI, and a subscript no longer stands apart from its formula.
- **Add a source takes papers and graphs, no longer data tables (site; no schema change).** A CSV or Excel file is
  refused with the command that adds it, `scale add-source FILE --into graph.json`, whose mappings and checks stay.
- **A DOI in Add a source looks the paper up and asks for its PDF (site; no schema change).** It was listed, then skipped
  after making an empty graph named by the DOI. The page now shows Crossref's title, authors, journal and year with a
  link to the paper, and the PDF dropped next is matched to it; Add them waits until there is a file to add.
