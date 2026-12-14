- **Tables of scanned pages in the document map (tools; no schema change).** On a scanned page, a table under its
  caption is now rebuilt from the page's OCR text layer: its columns from the column numbers printed under the
  header, or from where its numbers stand; the header lines joined per column; a label over two lines joined into one
  row. The segment is marked `ocr: true`, with a note to check each number against the page image. Captions numbered
  in Roman numerals (`Table II`) or set off by a dash (`Table II—`, `Figure 5—`) are read, and keyed by their
  number. A row label that prints a power of ten is listed with its factor (`row_factors`). A header that prints
  `× 10` with an exponent the OCR lost is listed under `powers_unread`, for a reading of the page image.
