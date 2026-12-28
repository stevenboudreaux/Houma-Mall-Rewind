# Wraps claw/prizes.json and claw/models.bin as scripts (claw/prizes.js, claw/models.js), so the page loads
# them with plain <script> tags: that works from any origin the page is opened from (a web view's own scheme too).
import base64, json, sys
d = sys.argv[1]
open(d + '/prizes.js', 'w').write('/* generated from prizes.json (tools/claw/make_prizes.py, embed.py) */\nwindow.CLAW_PRIZES=' + json.dumps(json.load(open(d + '/prizes.json')), separators=(',', ':')) + ';\n')
open(d + '/models.js', 'w').write('/* generated from models.bin (tools/claw/build_models.py, embed.py) */\nwindow.CLAW_MODELS="' + base64.b64encode(open(d + '/models.bin', 'rb').read()).decode() + '";\n')
