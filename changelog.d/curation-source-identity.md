- **A paper curated in the graph explorer is recognized when it comes again (site, tools, service; no schema
  change).** The page read the PDF and gave curation its text alone, so the Source carried no DOI, year or file digest
  and its title was the file's name: catal-commons, which matches a source by DOI, identifier, file digest, or title
  with year, could not tell it from a new one. The page now reads the DOI from the first two pages, confirms it with
  Crossref (only the DOI is sent) and gives `scale source start` the DOI, Crossref's answer and the PDF's sha256
  (`text_sha256`, as a PDF read on the command line records it); a DOI Crossref cannot resolve is kept with a note
  (`lookup_optional`). Without a DOI the brief asks the model to read the DOI, title and year from the title page,
  and the curation tools let it add those fields (and venue, authors) to the Source, never changing a DOI or year once
  recorded. `commons.unidentified` names a source that still could not be matched: the Done card and Contribute warn
  of it (Contribute goes on at a second click), and the intake's fold pull request asks the reviewer to add its DOI.
