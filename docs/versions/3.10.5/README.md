# v3.10.5: No header tips on touch screens

**Created:** 2026-12-28 20:37

A patch release after v3.10.4, from oiler's human test on 2026-12-28: on a phone, tapping a column header to sort left its glossary tip over the table. Agreed in chat the same day.

**Status:** built; waiting for the deploy.

## What the release changes

| Path | What it is |
|---|---|
| `browser/assets/style.css` | On devices that can't hover (`@media (hover: none)`), `.dash-tooltip` isn't shown, and the dotted underline on headers with a tip is removed. |

## Design

- `browser/table_style.py` gives header tips no duration, so a tip stays until the pointer leaves the header. A touch screen has no pointer to leave, so a tap to sort left the tip up.
- Devices that can't hover don't show the tips. Each definition is still in the glossary below the tables. Desktop is unchanged: a timed tip would vanish before a long definition is read.
- `!important` outranks the DataTable's inline header styles. CSS only, so there's no Python test.

## Progress

- **Built (2026-12-28).** Checked locally under gunicorn with the production headers, in headless Chrome: emulating a phone (390 pixels, touch, no hover), a tap on the OZ header sorts the column, no tip shows, and the header has no underline; at 1280 pixels with a mouse, hovering shows the tip and the underline, and a click sorts. 638 tests pass.

## Human test

1. On your phone, open `/skaters` and tap a column header twice: check the column sorts and no tip covers the table.
2. On a computer, hover a header with a dotted underline: check its tip still shows.
3. Record in "Results".

## Results

## Close-out

A patch release skips the close-out in `docs/versions/README.md`, apart from the `CHANGELOG.md` entry, the tag, and the GitHub Release.
