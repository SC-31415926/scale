- **Leaner, steadier fixed-call curation (tools; no schema change).** `python -m scale.curate_lines`:
  - Fix and completeness calls see the cited sentences and their neighbours, not the whole source. A fix is asked only
    about root problems (knock-on "not written above" problems are left out) and may change or drop only the lines that
    have a problem; a whole-section rewrite is refused.
  - Completeness asks for one row per uncited number (sentence, record, property, key, number, unit, what it is about);
    code places each row on its record by the record label's declared property type. Bounds, thresholds and ± alone
    are not values. Pages that are data listings are left out of the paper text and of completeness.
  - A new `computations` section; results name table columns by their printed `[number]`.
  - Rate-limited calls (HTTP 429) are retried with backoff, separately from server errors.
- **Line language (`scale.lines`).**
  - New `TABLE tab:rows -> records.property | col=variable ...` line writes each numeric cell of a table on its record.
  - `SERIES` accepts several series paired with several records, takes a missing unit from the axis label and makes a
    missing variable.
  - An off-by-one sentence citation is repaired when exactly one neighbouring sentence prints the number; record ids
    resolve case-insensitively; links are accepted in either order; a repeated value or an unknown field is reported
    and left out instead of failing the line.
- **Raster figures.** Readings are matched by legend and interpolated between points; a point read once is kept.
