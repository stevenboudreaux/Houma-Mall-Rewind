ball_cap.npz / ball_cap_color.png: the ball cap modelled by Rocketbox's artists for Professions/Security_Female_01
(Microsoft Rocketbox, MIT). V is relative to the wearer's head centre (rb_cast's cH: x right, y up, z front),
UV is per triangle corner in the cap's own texture, R is the wearer's head radius. rb_cast.py fits it to another
head ("garments": [{"type": "cap", "style": "rocketbox", ...}]), recolours the cloth and replaces the label.

## scan_cap (style "scan")

`scan_cap.npz`, `scan_cap_diffuse.png`, `scan_cap_normal.png` come from "Baseball Cap"
(https://sketchfab.com/3d-models/baseball-cap-1c1d34d73fd94e6b9e8f82b1eb7194a0) by Scott VanArsdale
(https://sketchfab.com/vanart), licensed CC-BY-4.0. The credit must appear in the game's credits.
Made by `scan_cap_prep.py` from the downloaded glTF (kept in the shared models-in folder, not in the repo):
parts decimated to about 18k triangles, textures reduced to 1024. rb_cast fits it per head (width, length,
height), presses modelled hair flat under it, removes hair cards under the crown, tints the cloth and
stitches the name on the front panels.
