// The CLAW machine's physics (prototypes/godot-mall/play/claw/sim.js), headless.
// Run: node tests/unit/claw/sim.test.mjs            (about a minute)
import assert from 'assert'; import fs from 'fs'; import { createRequire } from 'module';
import RAPIER from '../../../prototypes/godot-mall/play/lib/rapier3d-compat.mjs';
import { createSim, GEOM, shapesOf } from '../../../prototypes/godot-mall/play/claw/sim.js';
const require = createRequire(import.meta.url);
const CL = require('../../../prototypes/godot-mall/play/claw/logic.js');
const prizes = JSON.parse(fs.readFileSync(new URL('../../../prototypes/godot-mall/play/claw/prizes.json', import.meta.url)));
await RAPIER.init({});
const mk = (o) => createSim(RAPIER, Object.assign({ prizes, kinds: CL.KINDS, fill: CL.FILL }, o || {}));
let n = 0; function t(name, f) { f(); n++; console.log('ok ' + name); }
const TOTAL = CL.FILL.reduce((s, f) => s + f[1], 0);
function play(sim, x, z, strong) {
  const ev = []; assert.ok(sim.start(strong)); sim.place(x, z); for (let i = 0; i < 40; i++) sim.step(1 / 120);
  assert.ok(sim.drop()); let done = null, k = 0;
  while (!done && k++ < 120 * 40) for (const e of sim.step(1 / 120)) { ev.push(e.type); if (e.type === 'done') done = e; }
  return { done, ev };
}
function exposed(sim) {
  const tg = sim.items.map(i => ({ kind: i.kind, c: i.body.worldCom() }));
  return tg.filter(a => !tg.some(b => b !== a && Math.hypot(a.c.x - b.c.x, a.c.z - b.c.z) < 9 && b.c.y > a.c.y + 0.5));
}

t('every plush has physics shapes and a model description', () => {
  for (const k of Object.keys(CL.KINDS)) { const sh = shapesOf(k, { kinds: CL.KINDS, prizes }); assert.ok(sh.length >= 1, k); if (!CL.KINDS[k].capsule) assert.ok(prizes[k].mass > 20 && prizes[k].mass < 150, k); }
});
const sim = mk(); const saved = sim.fresh(20261228);
t('a fresh fill holds every prize, on the deck, inside the glass, none in the chute', () => {
  assert.strictEqual(saved.length, TOTAL);
  for (const k of Object.keys(CL.KINDS)) assert.ok(saved.some(i => i.kind === k), 'missing ' + k);
  saved.forEach(i => { assert.ok(i.p[1] > -0.5 && i.p[1] < 30, i.kind + ' y ' + i.p[1]); assert.ok(i.p[0] > GEOM.x0 - 1 && i.p[0] < GEOM.x1 + 1 && i.p[2] > GEOM.z0 - 1 && i.p[2] < GEOM.z1 + 1, i.kind + ' outside');
    assert.ok(!(i.p[0] < GEOM.chute.x1 && i.p[2] < GEOM.chute.z1 && i.p[1] < 0), i.kind + ' in the chute'); });
});
t('fills are deterministic for a seed', () => {
  const b = mk(); assert.deepStrictEqual(b.fresh(20261228), saved); assert.notDeepStrictEqual(mk().fresh(7), saved);
});
t('save and restore give the same pile back', () => {
  const b = mk(); b.restore(saved); assert.deepStrictEqual(b.save(), saved);
});
t('the claw hangs still at home, open, until a play starts; the joystick does nothing before', () => {
  const b = mk(); b.restore(saved); b.joy(1, 1); for (let i = 0; i < 120; i++) b.step(1 / 120);
  assert.ok(Math.abs(b.car.x - GEOM.home[0]) < 1e-6 && Math.abs(b.car.z - GEOM.home[1]) < 1e-6);
  const h = b.head.translation(); assert.ok(Math.abs(h.y - (GEOM.railY - GEOM.topLen)) < 0.3, 'head y ' + h.y);
  assert.ok(!b.drop(), 'drop before a play');
});
t('the gantry runs at its speed, stops at its limits, and the claw swings behind it', () => {
  const b = mk(); b.restore(saved); b.start(false); b.joy(1, 0); let lag = 0;
  for (let i = 0; i < 120; i++) { b.step(1 / 120); lag = Math.max(lag, b.car.x - b.head.translation().x); }
  assert.ok(Math.abs(b.car.vx - b.cfg.speed) < 0.5, 'speed ' + b.car.vx); assert.ok(lag > 0.3, 'the claw did not lag: ' + lag);
  for (let i = 0; i < 120 * 6; i++) b.step(1 / 120);
  assert.strictEqual(b.car.x, GEOM.xMax); assert.strictEqual(b.car.vx, 0);
});
t('a play runs the real cycle: down until the cord goes slack, close, up, home, open', () => {
  const b = mk(); b.restore(saved); const r = play(b, 5, 55, true);
  const order = ['touch', 'close', 'top', 'home', 'open', 'done']; let at = -1;
  order.forEach(e => { const i = r.ev.indexOf(e); assert.ok(i > at, e + ' out of order: ' + r.ev.join(',')); at = i; });
  assert.strictEqual(b.state.phase, 'idle'); assert.ok(Math.abs(b.car.x - GEOM.home[0]) < 0.2);
  assert.strictEqual(b.items.length + r.done.won.length, TOTAL);
});
t('the power falls to the carry setting after the pull time on an ordinary play, and stays full on a payout play', () => {
  for (const strong of [false, true]) { const b = mk(); b.restore(saved); b.start(strong); b.place(5, 55); b.drop(); let seen = 1, k = 0, up = false;
    while (b.state.phase !== 'release' && k++ < 120 * 30) { b.step(1 / 120); if (b.state.phase === 'up') { up = true; if (b.state.lift < b.cfg.pullTime - 0.02) assert.strictEqual(b.grip(), 1); } if (b.state.phase === 'settle') seen = b.grip(); }
    assert.ok(up); if (strong) assert.strictEqual(seen, 1); else assert.ok(Math.abs(seen - b.cfg.kWeak) < 0.02, 'carry power ' + seen); }
});
t('full power wins well-aimed grabs far more often than carry power; what is won leaves the pile', () => {
  const res = { true: 0, false: 0 }; let plays = 0;
  for (const seed of [11, 22]) { const s0 = mk(); const sv = s0.fresh(seed); const tops = exposed(s0);
    for (const strong of [true, false]) for (const tg of tops) { const b = mk(); b.restore(sv); const r = play(b, tg.c.x, tg.c.z, strong); if (strong) plays++;
      assert.strictEqual(b.items.length + r.done.won.length, TOTAL); r.done.won.forEach(w => assert.ok(!b.items.some(i => i.id === w.id)));
      if (r.done.won.length) res[strong]++; b.world.free(); } }
  console.log('   wins at full power ' + res.true + '/' + plays + ', at carry power ' + res.false + '/' + plays);
  assert.ok(res.true / plays > 0.35, 'full power wins too rarely'); assert.ok(res.false / plays < 0.32, 'carry power wins too often'); assert.ok(res.true > res.false * 1.5);
});
t('a drop over the empty chute wins nothing and moves nothing', () => {
  const b = mk(); b.restore(saved); const r = play(b, GEOM.home[0], GEOM.home[1], true);
  assert.strictEqual(r.done.won.length, 0); assert.strictEqual(b.items.length, TOTAL);
});
console.log(n + ' passed');
