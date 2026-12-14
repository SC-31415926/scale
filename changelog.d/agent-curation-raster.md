- **Raster figures in the fixed-call curation (tools; no schema change).** Each figure panel the drawing cannot
  give is now cropped from the page with a prompt, under `work/figures/raster/`. That covers an embedded image, a
  scanned page, and axes that cannot be calibrated. A reader writes one line per plotted point: a vision-capable
  model through `--figure-reader-model` or `python -m scale.rasterfigure read`, or a reader before the run. Each
  panel is read twice, independently. The points both readings agree on become a panel reading, cited like a vector
  point (`@fig2b:s1.m3`) with `reading: vision` evidence. The rest are listed as unconfirmed in the summary. An
  image that holds several lettered panels is split by the panels the reader names.
