- **The shared catalysis graph is titled SCALE Catalysis, and the reader renames their own graph from its card
  (explorer, tools; no schema change).** catal-commons' title, which the explorer's list shows, is now *SCALE
  Catalysis* (`graphs/catal-commons/header.json`); its id and folder stay `catal-commons`. A graph of the reader's own,
  when open, has a pencil on its card that turns its name into a field (Enter or Save renames, Escape or Cancel
  leaves it). A private graph made by Add a source is renamed in its file (`pagelab.rename`): its title and the
  `--title` of its manifest's `scale data new`, so its download carries the name and its commands still rebuild the
  graph byte for byte (`--title=NAME`, one word, so a name may start with a dash), and Contribute names it so. A graph
  opened from a file or curated by the service is renamed in the list only, kept so through a reload when the tab
  can store it, its file unchanged (the service's receipt signs a curated graph as it was); its contribution keeps
  the file's title. The repository's graphs, and a bundle drawn a window at a time, have no pencil.
