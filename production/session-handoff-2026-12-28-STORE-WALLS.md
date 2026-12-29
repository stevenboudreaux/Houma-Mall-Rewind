# Session handoff: STORE-WALLS (Dec 28, 2026)

**Branch:** `ws/store-walls`, from `ws/seamless-upfront` (`74cef19e`). Not merged, baked or published.

**Asked for (Steven):** "i can walk and pass through most store walls into the adjacent store please debug"

## What shipped
- `tools/store_walls.json` (279 walls in eight `gen/` folders) and `add_store_walls()` in `tools/build_mall.gd`.
- `tools/qa/store_walls_test.py`; "Store walls" in `design/godot-wings.md` has the cause and the kept openings.

## Checked
- All eight builds (wings 1, 2, 4, 5, both years) run headless: each `collide.json` is the old list plus its walls.
- `store_walls_test.py`: OK with the list, and OK `--as-baked` on a scratch copy after those builds.
  On this branch `--as-baked` still fails (13 joined groups), because `gen/` is not rebuilt here.
- The real player walked at the walls with the whole mall loaded: 1,701 (1990s) and 787 (2026) walks went into or
  through a wall before; after, none reaches another store. 128 and 33 still touch thin posts, door-frame edges,
  or stop a few cm into a surface.
- 1990s buy points, the lasso, the basement entrance and the Woolworth wall all still work.

## Added later on Dec 28: Gadzooks
- `swap` and `boxes` in `tools/store_walls.json`: the new car, mannequins and fixtures are solid.
- The real player, whole mall loaded: in and out on both sides of the car; 145 walks at the pieces, none ended inside
  one except up to 0.35 m into the car's front bumper (before: 144 of 149). Shoppers have a path on both sides.
- Wings 2 and 4 rebuilt in a scratch copy; wing 2's list matches the browser copy's, apart from the directory sign,
  which `ws/directory-dillards` moves.
- The pieces themselves are not in the repo's builder: it still makes the old car, so bake with the gz* packs or
  the boxes will be invisible.
- The browser copy has the walls and these boxes.

## Added later on Dec 28: Kay-Bee
- Five boxes for wing 1 in `tools/store_walls.json`; see "Store walls" in `design/godot-wings.md`.
- The real player, whole mall loaded: 919 walks at the 30 floor pieces, none went inside one (before: 130 of 924). Both
  aisles, the way out and the basement door work. Shoppers did not go into Kay-Bee before this either.
- The PlayStation kiosk has its own box, last in the list, in case it moves. It fills a dead end by the counter and does
  not narrow the way in; you can walk up to its screen.
- Tightest spot on the way in: 0.58 m between the yellow display and the spinner.

## Added later on Dec 28: Spencer's 2026
- 14 old boxes out, 19 new ones in, for `w2y26`; see `design/godot-wings.md`.
- The real player, 2026 mall loaded: all three aisles, the middle and the checkout can be reached; 732 walks at the new
  fixtures, none went inside one. Shoppers still go in. Clothes on the round tee rack stick out about 0.3 m past its box.
- Goes in with the sp*2026 pieces, not before.

## Added Dec 29: Sound Shop and Blockbuster Music (1990s)
- New boxes for both; Blockbuster can now be entered. See `design/godot-wings.md`.
- The real player walked in, all the way round both and out; 451 walks at the boxes, none went inside one; no way from
  Blockbuster into its neighbours. Shoppers go into both. Tightest: 1.75 m.
- Goes in with the music store pieces, not before. A local-build patch with the same change is in the project files.
- `tools/make_layout_2026.py` was not re-run: its 2026 layout is unchanged.

## Added Dec 29: Kay-Bee front displays moved
- The real player walks straight in down both sides, round the island and up to the kiosk; 274 walks at the displays,
  none went inside one. Shoppers still only stop at its window, as before.
- The Mac app thread put its own boxes in the app; the spinner's old post at (-11.25, -55.95) was left there and was
  reported to that thread. The browser copy does not have this change yet.

## Known limits
- 2026 interactables were checked on a slightly larger earlier version of the list, not re-run on the final one.
- Shoppers no longer enter Mitchell's, Optical Outlet and Concepts (1990s). Their own doors are too tight on the
  shoppers' 1 m grid; shoppers only got in through the neighbour's wall.
- Not watched in a browser by the worker.

## To do at the next bake
- `gen/` is deliberately not committed: rebuilding changes the wing hashes and makes the stand-ins stale. Build all
  eight, then the usual stand-in recaptures before a publish.

## Look at
- Any store wall in either year, and the kept openings above.
