- **The re-read after a schema upgrade finds and keeps more values (skill script; no schema change).**
  `skills/upgrade-curation/scripts/reread.py`:
  - Value hits read numbers listed before one unit ("690, 1023, and 2920 cm–1"), a number with a ± uncertainty, an
    exponent written with an en dash and a unit split by a soft hyphen. An English word after a unit ("95.6 % at")
    is no part of it, and a figure's number before a value is not listed with it. A value the graph holds only on
    another page no longer hides a hit.
  - Values moved onto an added kind or property are no longer undone: evidence items without an id get one, and a new
    Variable takes the graph's id prefix even when the graph has no Variable yet.
  - A value key written with stray spaces is read, a target that names no record is dropped instead of the value, a
    quote shortened with an ellipsis keeps the piece that prints the number, and a number glued to a word
    ("CO2−") is no end of a range.
