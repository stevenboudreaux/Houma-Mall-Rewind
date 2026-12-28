# Session handoff: DIRECTORY-SIGN (Dec 28, 2026)

**Branch:** `ws/directory-dillards`, from `ws/store-walls` (`56ba3447`). Not merged, baked or published.

**Asked for (Steven):** "move the mal directory sign to somewhere closer to this, more centered to the dillards entrance
but areound here in depth", with a circle on the Dillard's court floor in a screenshot.

## What shipped
- Kiosk 4 (1990s only) moves from (-15, 69.5), in front of Gryder's, to (-4, 61.75): the middle of Dillard's front,
  at the depth he circled. It still faces north.
- `tools/stores/directory/directory_data.json` (the build's spot), `data/directory_twins.json` (time travel),
  `tools/qa/menu_unit_test.gd` (one new check), `design/godot-directory.md`.

## Decided here
- He circled a little west of the entrance's middle and wrote "more centered to the dillards entrance": the middle won.

## To do at the next bake
- `gen/` and `wing2.tscn` are not committed, as on `ws/store-walls`: rebuild wing 2 (1990s). The sign is built dynamic,
  so it needs no lightmap bake of its own, but the rebuild changes the wing hash: recapture the stand-ins.

## Checked
- `menu_unit_test.gd`: OK (65 checks). In a cloud copy of the local build: the sign blocks from all four sides, there is
  clear floor on both sides, the old spot is free, the reader opens and closes, and time travel lands at the same spot
  in 2026. `production/qa/evidence/directory-sign-dillards-2026-12-28.jpg` is before and after from his angle.
- Not checked: shoppers walking past it (none came near during the test), and the real browser.

## Local copy
- Browser copy: installed with `local-patch/directory/apply_directory.py`. Mac app: handed to its thread, for the next
  time the app is closed.
