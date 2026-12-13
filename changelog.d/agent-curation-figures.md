- **Vector figures in the fixed-call curation (tools; no schema change).** `python -m scale.curate_lines` now reads
  each figure the document map finds drawn as vector paths: its panels are found from their letters and read from the
  drawing with `scale.vectorfigure`, and the model records the plotted values in a figures section, citing a figure
  point (`@fig2b:s1.m3`) as evidence. The compiler takes the value's figure evidence and uncertainty from the reading
  and rejects a number that is not the one read at that point. Raster figures, figures with no region and panels whose
  axes cannot be calibrated are listed in the summary for a reading by eye. The readings are kept in `work/figures/`.
