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

## Round 3 (Dec 28, the cause itself, asked for by the director)
- `scripts/wing_stream.gd`, `_resync_now()`: a surface counts as a copy only when its box also matches (`SAME_BOX`, 0.3 m),
  not just its material and vertex count. Two equal surfaces in one mesh are no longer taken for copies of each other.
- Back in view, 1990s, between wings 1 and 2: 5 surfaces. In `misc`, the glass storefront's frame, kick and piers near
  (-133, 63) from wing 1, and the one near (7, 10) from wing 2; in `a2_shell`, a black trim strip. Nothing changes in 2026.
- Checked, whole mall loaded, both years, home wing 1 and 2, with and without the sign's rename: no directory part hidden,
  true copies still hidden. Working out who draws what takes 2 to 5 ms, as before; the first time, when the boxes are
  read, the longest was 8 ms against 5 to 7 (headless, cloud machine). Frame rate on a real screen was not measured.
- Known: 14 more triangles are drawn by two wings, one shop side wall at x 12, z 6 to 10. Wing 4 already drew it a second
  time. In three views (`production/qa/evidence/wing-stream-misc-by-wing-2026-12-28.jpg`: wing 1, wing 2, both) one wing
  wins cleanly with no speckle, in the Compatibility renderer only. The two bakes tint it a little differently.
- Do not trim those triangles: `_trim` swaps the mesh, and the engine drops an instance's lightmap when its mesh is
  swapped, for good. Tried and seen: the storefront goes dark. `_trim` is safe only for `dyn_` meshes.
- Local: `apply_wing_stream.py` (12 wing packs, browser copy). The Mac app needs the script in its next build.
- Installed in the browser copy Dec 28, 18:05 UTC: `apply_directory_far.py` and `apply_wing_stream.py`, each with its own
  undo; every size in `index.html` matches. Not opened in a real browser. The Mac app gets both at its next build.
