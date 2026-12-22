- **The contributors board names each source by its title, with a link to it (site, tools; no schema change).** A
  contributor's sources were listed by file slug (`10.1038-s41467-022-29926-w`). Each now shows the paper's title and
  its DOI, or a patent's number, linking to it; a source with neither shows its title alone. `commons.leaderboard` adds
  `title`, `ref` and `url` to each contribution, read from its Source record.
- **The contributors board counts only sources that are not free to read (site, tools, service; no schema change).** A
  source that is open access (any Creative Commons licence) or in the public domain joins catal-commons and keeps its
  credit in `contributors.yaml`, but is neither counted nor listed on the board (`rights.openly_available`). The intake
  now records what Crossref says of a licence it does not accept, so that a CC BY-NC source is known as open access.
  `rights.yaml` is corrected for 56 sources recorded as "not verified": 55 patents and early texts take the
  public-domain entry the methanol example already holds, and Pillai et al. 2023 its CC BY licence from Crossref.
