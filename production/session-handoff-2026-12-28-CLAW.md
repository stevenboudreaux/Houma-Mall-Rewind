# Session handoff: CLAW (Dec 28, 2026)

Branch `ws/CLAW`, from `main` (c60232a). Worker session. Not merged, not baked, not published, nothing
uploaded. Design note: `design/storefronts/pocket-change.md`, "CLAW rebuilt on real physics".
Research doc (real crane mechanics, and how 3D games reproduce them): https://claude.ai/artifact/9s67ksXZdGPFZtzA6eTWJ6

Steven's ask: "completely elevate the claw game maybe starting from the ground up. the cabinet and prizes
assets inside need to be elevated to better detail and the game mechanics need work too", then "start a
research project where you can look at both the real claw game mechanics as well as how 3d renderings and
games make it translate perfectly to a game environment".

## What shipped
1. **The claw game is rebuilt on a physics world.** The claw hangs on a cord and swings, three fingers
   close with a real grip strength, every prize is a body with weight and friction, and a prize is won
   only by actually falling down the chute. The old rule (grip × centred × lift) is gone from the page.
2. **A real crane's cycle and settings:** the cord goes slack on touch-down, pickup power for 1 s of
   lifting, then carry power (2.5 % of pickup), home, open. Every 5th play since the last win keeps
   pickup power all the way. No play is forced to lose.
3. **Prizes:** the same seven characters, each now one fused plush model (5,200 triangles, seams, bead
   eyes, fleece) made in Blender from one part list that also gives the physics its shape. Ticket
   capsules, POG capsules and the slammer as before.
4. **Cabinet:** lit marquee, tube light with shadows, glass with reflections, printed back panel, felt
   deck, fenced chute, prize door that swings on a win, carriage on rails, chrome claw.
5. Money, tickets and prizes go through `play/lib/mallbank.js` exactly as before (file not edited).

## Wings and years that changed
None. Only the web page and its folder. No `gen/` file, no scene, no bake. The mall's own crane cabinets
(`pocket_change` store) are untouched and still show their baked bears.

## Files
- `prototypes/godot-mall/play/claw.html` (rewritten), `play/claw/logic.js` (`CONFIG.payoutEvery`,
  `strongPlay()` added; everything else kept and still exported).
- New in `play/claw/`: `sim.js`, `prizes.json`, `prizes.js`, `models.js` (1.3 MB, the seven models as
  base64), `fleece_n.webp`, `felt.webp`, `back.webp`.
- New tools, `prototypes/godot-mall/project/tools/claw/`: `make_prizes.py`, `build_models.py` (needs
  `pip install bpy`), `embed.py`, `paint_extra.py`.
- New tests: `tests/unit/claw/sim.test.mjs`, `tests/unit/claw/page_test.mjs`.
- `design/storefronts/pocket-change.md`: one new section.

## Checks run (cloud box, Dec 28)
- `node tests/unit/claw/logic.test.js`: 10 passed.
- `node tests/unit/claw/sim.test.mjs`: 10 passed (full power won 19 of 37 grabs, carry power 5 of 37).
- `tests/unit/claw/page_test.mjs` in headless Chromium (software GL): passed. $100.00 start, token takes
  25¢, the clock drops the claw, a full-power play won a nutria (item `pc_claw_nutria` in the inbox; an
  earlier run won 75 tickets, credited), the pile is the same after a reload, a broke player cannot
  play, 0 page errors, physics 0.12 ms per frame.
- 40 fills: 29 prizes each, none outside the box.
- Looked at: stills of the cabinet, the prize line-up, a play sequence, and a filmed win.

## What to check (not tested here)
- **The Mac app's web view (WKWebView).** Only Chromium was run. The page uses an ES module script, the
  Rapier wasm (as the pusher does) and a 1.3 MB script of model data. First thing to look at if the page
  is blank in the app: the loading card prints what failed to load, and the same text is stored in
  `mall.claw-error` (a key the app's shell keeps; removed again once the game starts).
- Frame rate on a real GPU (shadows and two glass layers are new), a controller's stick and A button,
  touch.
- The feel: how often a normal play wins, the swing of the claw, the speed of the carriage. All are
  numbers in `DEFAULTS` in sim.js and `CONFIG` in logic.js.

## Known bugs / limits
- In 3 of 40 fills one prize was still creeping (more than 1 cm) when the fill ended; it settles in play.
- A saved pile from the old page is thrown away and the machine is refilled.
- `face.webp`, `faces.webp`, `fur.webp` are still in `play/claw/` (written by `paint_claw_game.py`) and
  no longer loaded.
- The old rule functions in logic.js (targeting, hold, slip) are unused by the page; kept for the tests.

## Cleanup for Steven
None.

## Open questions for Steven
1. Odds: every 5th play at full strength and honest physics between. Easier, harder, or no helper at all?
2. The mall's cabinets still show bears, not these prizes. Matching them needs a rebuild and rebake of
   the arcade's wing.
3. Sounds are synthesized. Recorded crane sounds would need a source (free or paid; no purchase made).
