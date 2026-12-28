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

## Round 2 (Dec 28, Steven: "sign isn't visible from a distance also make sure it's completely centered")
- Cause: `scripts/wing_stream.gd` hides a mesh in the second wing when an equally named one in the first has the same
  material and vertex count. Wings 1 and 2 have equal `dyn_directory` meshes, so from wing 1 the wing 2 directories were
  hidden (Dillard's and JCPenney), and from wing 2 the wing 1 ones; in 2026 too. Older than the move.
- Fix: `kiosk.gd` names the mesh per wing. Locally: `apply_directory_far.py` renames the node in `w2` and `w2y26`.
- Centring: Dillard's sign, fascia, opening and glass have their middle at x = -4.00; the sign is at x = -4.00. No move.
- Checked: whole mall loaded, both years, home wing 1 and 2: no directory part hidden (before: 11 or 12 of 12).
- Same cause, not fixed here: a few 1990s surfaces in `a2_shell` (md_black) and `misc` (4, one of them bronze) also match
  by count at different places in wings 1 and 2.
