- **One licence rule for every route into catal-commons (tools and the web service; no schema change).** The explorer
  and the commons intake kept a source's quotes only under CC BY or in the public domain, but `scale graph contribute`
  and the web service took the rights entry a curation recorded, which classes every Creative Commons licence as open,
  so a source under NonCommercial or NoDerivatives terms kept all its quotes in a graph whose records are CC-BY-4.0.
  Every route now holds a source to the same rule (`rights.commons_rights`, applied by `commons.contribute`): an open
  source keeps its quotes in the commons only under CC BY, as a URL, an Unpaywall name or an SPDX id, and is otherwise
  taken as in copyright there, its basis saying why; a public-domain entry a person recorded (a patent, an article
  published before 1931) passes as it is, but not one that also names another Creative Commons licence. `scale source
  start` reads only the licences Crossref gives the published text in force (`rights.published_licences`), so a
  licence of the accepted manuscript or for text mining only no longer makes an article open; it classes a source
  public domain only when every licence is, and records the licence of an open copy it read that is a manuscript as
  such (`cc-by (accepted manuscript)`), which the reader may quote under in their own folder and the commons does not
  count as the published text's. The web service asks Crossref for a
  graph curated in the reader's browser and keeps its quotes when the rule allows, instead of withholding them all.
  A reader's own folder still classes every Creative Commons licence as open and keeps its quotes.
