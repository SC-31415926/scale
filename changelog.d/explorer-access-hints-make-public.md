- **The explorer says that only a public graph can be contributed, and Make public… copies a private graph to a public
  one (explorer, tools; no schema change).** Add a source's access choice now says to choose Public to contribute a
  graph to catal-commons later. A graph's access is fixed when it is made, so a private graph's Visibility offers
  *Make public…*: a new public graph made by the private graph's own steps (its manifest's) with the sources the
  reader ticks, papers ticked first and a table or merged graph left out unless ticked (`pagelab.public_copy`). The
  private graph is untouched, and the copy's manifest rebuilds it on the command line.
- **Add a source folds a new graph's project and lab under Advanced (site; no schema change).** Most graphs keep the
  defaults (`lab:project/my-project`, `lab:org/my-lab`), which stay in the browser and the download and are left out
  of a contribution, so the form shows only the title and who may read it. Advanced opens by itself for Team and
  Consortium access, which those ids define; an emptied field falls back to its default.
