- **A contributor may let the maintainers keep a private copy of a paper, to curate it again (site, service; no schema
  change; off until set up).** With `SCALE_MAILBOX_URL` set in `site/config.js`, Contribute shows a box, ticked by
  default, that lets the maintainers keep the paper's PDF and page text; a contributor may untick it. They go to a private mailbox (`service/source-mailbox`, open access papers only
  unless its `ACCEPT` says otherwise), and `python -m scaleweb.mailbox` collects them on the maintainers' computer into
  the archive `--recurate` reads, with an `index.csv` of DOI, title, year and authors. Nothing of a paper is published.
