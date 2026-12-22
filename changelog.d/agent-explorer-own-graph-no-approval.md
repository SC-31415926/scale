- **A graph made in the explorer is asked about without a second approval (explorer; no schema change).** A question
  with the reader's own key about a private graph they made there (Curate a source) stopped at "Not sent: this
  graph holds records whose access is institution" until they approved the provider, again after every reload. Asking
  with their own key is the choice to send it, so the question is now sent. A graph opened from a file
  or a bundle, and a question to the SCALE service, still ask first.
- **A graph you made or curated in the explorer can be deleted from its card (explorer; no schema change).** A bin left
  of the pencil deletes the open graph from this browser, its working copy included, after asking. A file you opened and
  the repository's graphs have none, and a download or a contribution stays.
- **The card of a graph made in the explorer says "added by you in this browser", without a count of its sources
  (explorer; no schema change).** The count read "1 sources" for a graph of one.
- **The graph list no longer marks a graph as not downloaded, by a box above it or a dot on its badge (explorer; no schema change).** Curate a
  source asks for the download when it ends and the graph's card keeps its Download; the page
  still asks before a tab with such a graph closes.
- **Add a source is now Curate a source, and takes up to 5 files at once: `.pdf`, `.csv`, `.xlsx`, `.txt` (explorer; no
  schema change).** Data tables are taken again, each confirmed before it goes in. A graph file, a bundle or a private
  graph's download is no longer merged there: *Open a graph or bundle* opens it. The files go into a new local graph
  unless the reader picks another, and the form asks only a title and Private or Public, no longer a project and a lab.
- **Every local graph has Contribute (explorer; no schema change).** A private graph is contributed as a public copy of
  the sources its reader ticks; the private graph stays as it is. A graph opened from a file can be contributed too.
- **The public copy of a private graph with a curated paper is public (tools; no schema change).** The paper's records
  kept the private graph's access in the copy (`pagelab.public_copy`), so its contribution was refused.
- **A contribution no longer carries the contributor's project and lab ids (tools; no schema change).** The records were
  left out, but the header's stewardship still named them in the pull request (`commons.contribution`).
- **The README says how to use the explorer, curate and contribute as they are now (docs).** One Contribute section covers
  the explorer and the agent paths, what is shared and what is withheld; Install names the PyPI release and says when the
  current code is needed (a graph on a newer schema). The pages that called the commons empty, or said that no release
  existed, are corrected.
