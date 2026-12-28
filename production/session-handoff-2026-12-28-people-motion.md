# People motion (ws/people-motion), Dec 28 2026

Steven: "their legs dont move right its offputting"; a shopper at an arcade cabinet had an arm behind the back.

## What changed
- `tools/blender/cast/rocketbox/rb2glb.py`: Rocketbox bodies are now rested along the clip skeleton's own limb
  directions (npc/anims.json `rest`), not ideal axes. Before, feet sat ~7 cm ahead of the hips and people leaned back.
  `DUMP_O=<json>` writes the per-bone offsets the clip converter needs.
- `tools/npc/rb_clips.py` (Blender) + `tools/npc/rb_clips.gd` (Godot): convert Rocketbox's own motion capture
  (MIT, Assets/Animations) onto the rebuilt bodies and add the clips to npc/anims.res. `tools/npc/rb_cliplist.txt`
  is the mapping used: 13 walks and 12 standing idles, separate for men and women. Sit, arcade, talk and gesture
  clips are still the Mixamo ones.
- `scripts/npc_rig.gd` line 119: the elbow pole's x sign was reversed, pulling elbows inward behind the back
  whenever hands_to() is used (arcade). One sign.
- `rb_cast.py`, `rb_paint.py`: flatten, lettering, body_px, cap text (for store uniforms, not yet approved).
- QA films: `tools/qa/people_walkcmp.gd`, `people_arcade.gd`, `people_slip.gd`.

## Not in this branch
The rebuilt GLBs, the new npc/anims.res / anims.json and the npcs.json walk and idle lists are not committed. They
are the local patch in the project files folder `avatars/motion/` (apply_motion.py), with the people patch
`avatars/patch/` before it. A bake from the repo will not have them until someone commits the built files.

## Checked
Stance-foot slip 0.4-0.7 m/s before, 0.04-0.19 m/s after. Whole 1990s mall loaded in a cloud copy, no errors.
apply_motion.py and the store walls patch (apply_walls.py) applied in either order keep each other's changes.

## Not checked
2026 wings, the Mac app, seated and counter poses up close. Girl children use the adult women's conversion.
Turn clips are not used by the game.
