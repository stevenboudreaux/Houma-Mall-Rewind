/* CLAW machine physics (play/claw.html, the Dec 28 2026 rebuild). One crane as a Rapier world: the
 * gantry, a claw head hanging from it on a cord, three motor-driven prongs and every prize as a
 * body with its own weight and shape. No DOM and no three.js: the page draws what this moves, and
 * the Node tests (tests/unit/claw/sim.test.mjs) run the very same world headless.
 *
 * Why physics (research: the "Claw machine research" doc, Dec 28 2026): a real claw is a solenoid
 * that pulls the prongs shut with a force the board sets. It grips at full power while it closes
 * and for the "pull time" of the lift, then drops to the "carry" power, and a prize that is not
 * hooked well slides out. The claw hangs on a cord, so it swings when the gantry starts and stops.
 * Here the prongs' motors are springs whose stiffness is that power, so wins and slips happen for
 * reasons the player can see. Nothing is decided by a dice roll at the moment of the grab.
 *
 * Units: centimetres, grams, seconds (gravity 981 cm/s^2). Frame: x = the player's right, y = up
 * with y = 0 the prize deck, z = into the machine (the control panel's front edge is z = 0), so
 * page metres = these / 100 (+ the deck's height).
 *
 * Usage:
 *   const sim = createSim(RAPIER, { prizes: <claw/prizes.json>, kinds: CLAW.KINDS, fill: CLAW.FILL, ...CONFIG });
 *   sim.fresh(seed) or sim.restore(savedItems);
 *   sim.start(strongCarry);       // a paid play begins: the joystick is live
 *   sim.joy(jx, jz);              // -1..1 each
 *   sim.drop();                   // the button (or the clock)
 *   const events = sim.step(dt);  // fixed 120 Hz steps inside: [{type:'touch'|'close'|'top'|'home'|'open'|'won'|'slip'|'thud'|'done', ...}]
 *   sim.save();                   // prize poses for localStorage
 */

export const GEOM = {
  x0: -37, x1: 37, z0: 18.3, z1: 88.7,                 // the glass, inside faces
  chute: { x0: -37, x1: -16.5, z0: 18.3, z1: 40.5 },    // the prize chute (front-left corner)
  fenceH: 16.5,                                         // the chute's glass fence above the deck
  chuteDepth: 30,
  railY: 64,                                            // the cord leaves the carriage here
  topLen: 7.5,                                          // cord paid out when wound fully up
  xMin: -28.5, xMax: 28.5, zMin: 27, zMax: 80,          // the gantry's limit switches
  home: [-26.8, 29.4],                                  // over the chute
  headR: 3.0, headH: 7.0, pivotY: -9.5, pivotR: 1.6,    // the claw head (origin = where the cord ties on)
  // one prong, in its own plane: [radial, y] from its pivot, open as built
  prong: [[0, 0], [2.6, -3.0], [3.6, -7.4], [3.3, -11.2], [1.9, -13.9], [0.4, -14.7]],
  prongR: 0.42,
  openAngle: -0.36, closeAngle: 0.0,                        // radians about the pivot (+ = closing)
  capsuleR: 3.8
};

export const DEFAULTS = {
  speed: 20, accel: 90,            // gantry cm/s and cm/s^2 (a geared motor: up to speed in a quarter second)
  dropSpeed: 27, liftSpeed: 19, homeSpeed: 21,
  pickupTime: 0.55,                // closed at the bottom before the winch starts (ICE: "pickup time")
  pullTime: 1.0,                   // full power while rising (ICE: "pull time", 1 s)
  rampTime: 0.6,                   // then the power falls to the carry setting over this long
  topPause: 0.5, homePause: 0.35, openTime: 1.3,
  kStrong: 1.0e6,                  // prong motor stiffness at full power (dyn cm / rad)
  kWeak: 0.025,                    // the carry power on an ordinary play, as a share of full
  kOpen: 3.0e6, kDamp: 6.0e4,
  headMass: 240, prongMass: 5,  headAngDamp: 4.0,
  tipFric: 0.2, prizeFric: 1.0,     // polished chrome fingers; a multiplier on every prize's own friction
  iters: 8
};

const DT = 1 / 120;
const G_CLAW = (0x0002 << 16) | 0xfffd;     // claw parts do not collide with each other

function mulberry(seed) { let a = seed >>> 0; return function () { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function qAxis(x, y, z, a) { const s = Math.sin(a / 2); return { x: x * s, y: y * s, z: z * s, w: Math.cos(a / 2) }; }
function qMul(a, b) { return { x: a.w * b.x + a.x * b.w + a.y * b.z - a.z * b.y, y: a.w * b.y - a.x * b.z + a.y * b.w + a.z * b.x, z: a.w * b.z + a.x * b.y - a.y * b.x + a.z * b.w, w: a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z }; }
function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }

/** The physics shapes of one prize kind: [{type:'ball'|'capsule', r, hh, axis, x, y, z, vol}]. */
export function shapesOf(kind, cfg) {
  const k = cfg.kinds[kind];
  if (k.capsule) { const r = GEOM.capsuleR; return [{ type: 'ball', r: r, x: 0, y: 0, z: 0, vol: 4 / 3 * Math.PI * r * r * r }]; }
  const out = [];
  cfg.prizes[kind].parts.forEach(function (p) {
    if (!p[7]) return;
    const rx = p[4], ry = p[5], rz = p[6], mx = Math.max(rx, ry, rz), mn = Math.min(rx, ry, rz);
    if (mx / mn < 1.3) { const r = (rx + ry + rz) / 3; out.push({ type: 'ball', r: r, x: p[1], y: p[2], z: p[3], vol: 4 / 3 * Math.PI * r * r * r }); return; }
    const axis = mx === rx ? 'x' : (mx === ry ? 'y' : 'z');
    const r = (rx + ry + rz - mx) / 2, hh = Math.max(0.05, mx - r);
    out.push({ type: 'capsule', r: r, hh: hh, axis: axis, x: p[1], y: p[2], z: p[3], vol: Math.PI * r * r * (2 * hh) + 4 / 3 * Math.PI * r * r * r });
  });
  return out;
}

export function createSim(R, opts) {
  const cfg = Object.assign({}, DEFAULTS, opts || {});
  const g = Object.assign({}, GEOM, cfg.geom || {});
  const world = new R.World({ x: 0, y: -981, z: 0 });
  world.timestep = DT;
  const ip = world.integrationParameters;
  if ('numSolverIterations' in ip) ip.numSolverIterations = cfg.iters;

  // ---------------------------------------------------------------- the box
  const fixed = world.createRigidBody(R.RigidBodyDesc.fixed());
  function slab(x0, x1, y0, y1, z0, z1, fr) {
    return world.createCollider(R.ColliderDesc.cuboid((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2).setTranslation((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2).setFriction(fr === undefined ? 0.6 : fr).setRestitution(0.1), fixed);
  }
  const c = g.chute, T = 3;
  slab(c.x1, g.x1, -T, 0, g.z0, g.z1, 0.7);                 // the deck (felt), beside the chute
  slab(g.x0, c.x1, -T, 0, c.z1, g.z1, 0.7);                 // and behind it
  const TW = 40;        // the glass is modelled thick, so nothing can be pushed through it
  slab(g.x0 - TW, g.x0, -g.chuteDepth, g.railY + 6, g.z0 - TW, g.z1 + TW, 0.25);   // glass: left
  slab(g.x1, g.x1 + TW, -T, g.railY + 6, g.z0 - TW, g.z1 + TW, 0.25);              // right
  slab(g.x0, g.x1, -g.chuteDepth, g.railY + 6, g.z0 - TW, g.z0, 0.25);             // front
  slab(g.x0, g.x1, -T, g.railY + 6, g.z1, g.z1 + TW, 0.25);                        // back
  slab(g.x0 - TW, g.x1 + TW, g.railY + 8, g.railY + 8 + TW, g.z0 - TW, g.z1 + TW, 0.25);   // the top
  slab(c.x1, c.x1 + 0.6, -g.chuteDepth, g.fenceH, g.z0, c.z1 + 0.6, 0.25);      // the chute's fence: right
  slab(g.x0, c.x1, -g.chuteDepth, g.fenceH, c.z1, c.z1 + 0.6, 0.25);            // and back
  slab(g.x0, c.x1, -g.chuteDepth - T, -g.chuteDepth, g.z0, c.z1, 0.9);          // the bin under the chute
  let lid = null;     // closes the chute while the machine is being filled
  function setLid(on) {
    if (on && !lid) lid = [slab(g.x0, c.x1 + 0.6, 0, 28, g.z0, c.z1 + 0.6), slab(c.x1 - 0.2, c.x1 + 0.6, 28, g.railY, g.z0, c.z1 + 0.6), slab(g.x0, c.x1, 28, g.railY, c.z1 - 0.2, c.z1 + 0.6)];
    else if (!on && lid) { lid.forEach(function (l) { world.removeCollider(l, true); }); lid = null; }
  }

  // ---------------------------------------------------------------- the gantry and the claw
  const car = { x: g.home[0], z: g.home[1], vx: 0, vz: 0 };
  const carriage = world.createRigidBody(R.RigidBodyDesc.kinematicPositionBased().setTranslation(car.x, g.railY, car.z));
  let len = g.topLen;
  const head = world.createRigidBody(R.RigidBodyDesc.dynamic().setTranslation(car.x, g.railY - len, car.z).setLinearDamping(0.35).setAngularDamping(cfg.headAngDamp).setCanSleep(false).setCcdEnabled(true));
  world.createCollider(R.ColliderDesc.cylinder(g.headH / 2, g.headR).setTranslation(0, -g.headH / 2, 0).setMass(cfg.headMass * 0.85).setFriction(0.3).setCollisionGroups(G_CLAW), head);
  world.createCollider(R.ColliderDesc.ball(2.0).setTranslation(0, g.pivotY + 0.6, 0).setMass(cfg.headMass * 0.15).setFriction(0.3).setCollisionGroups(G_CLAW), head);
  let rope = null, ropeLen = -1;
  function setRope(L) {
    if (rope && Math.abs(L - ropeLen) < 0.02) return;
    if (rope) world.removeImpulseJoint(rope, true);
    rope = world.createImpulseJoint(R.JointData.rope(L, { x: 0, y: 0, z: 0 }, { x: 0, y: 0, z: 0 }), carriage, head, true);
    ropeLen = L;
  }
  setRope(len);
  const prongs = [];
  for (let i = 0; i < 3; i++) {
    const a = i * Math.PI * 2 / 3 + Math.PI / 6, ca = Math.cos(a), sa = Math.sin(a);
    const px = ca * g.pivotR, pz = sa * g.pivotR;
    const body = world.createRigidBody(R.RigidBodyDesc.dynamic().setTranslation(car.x + px, g.railY - len + g.pivotY, car.z + pz).setAngularDamping(1.0).setCanSleep(false).setCcdEnabled(true));
    const yaw = qAxis(0, 1, 0, -a), segs = g.prong.length - 1;
    for (let s = 0; s < segs; s++) {
      const p0 = g.prong[s], p1 = g.prong[s + 1], dx = p1[0] - p0[0], dy = p1[1] - p0[1], L = Math.hypot(dx, dy);
      const mxr = (p0[0] + p1[0]) / 2, my = (p0[1] + p1[1]) / 2;
      const rot = qMul(yaw, qAxis(0, 0, 1, Math.atan2(-dx, dy)));
      world.createCollider(R.ColliderDesc.capsule(L / 2, g.prongR).setTranslation(ca * mxr, my, sa * mxr).setRotation(rot)
        .setMass(cfg.prongMass / segs).setFriction(s >= segs - 2 ? cfg.tipFric : cfg.tipFric * 0.65).setCollisionGroups(G_CLAW), body);
    }
    const jd = R.JointData.revolute({ x: px, y: g.pivotY, z: pz }, { x: 0, y: 0, z: 0 }, { x: sa, y: 0, z: -ca });
    const j = world.createImpulseJoint(jd, head, body, true);
    j.setContactsEnabled(false);
    j.setLimits(g.openAngle - 0.02, g.closeAngle);
    j.configureMotorModel(R.MotorModel.ForceBased);
    j.configureMotorPosition(g.openAngle, cfg.kOpen, cfg.kDamp);
    prongs.push({ body: body, joint: j, a: a });
  }
  let grip = 0, gripK = cfg.kOpen, closing = false;      // grip = the power in use, as a share of full
  function setGrip(close, share) {
    closing = close; grip = close ? share : 0;
    gripK = close ? cfg.kStrong * share : cfg.kOpen;
    prongs.forEach(function (p) { p.joint.configureMotorPosition(close ? g.closeAngle + 1.0 : g.openAngle, gripK, cfg.kDamp); });
  }

  // ---------------------------------------------------------------- prizes
  const items = [];     // { id, kind, body, r }
  const shapeCache = {};
  function addItem(id, kind, pos, rot, asleep) {
    const k = cfg.kinds[kind], pz = cfg.prizes[kind];
    const sh = shapeCache[kind] || (shapeCache[kind] = shapesOf(kind, cfg));
    const mass = k.capsule ? 34 : pz.mass, fric = (k.capsule ? 0.45 : pz.fric) * cfg.prizeFric;
    const vol = sh.reduce(function (s, x) { return s + x.vol; }, 0);
    const bd = R.RigidBodyDesc.dynamic().setTranslation(pos.x, pos.y, pos.z).setRotation(rot).setLinearDamping(k.capsule ? 0.4 : 0.6).setAngularDamping(k.capsule ? 1.8 : 1.6).setCcdEnabled(true);
    const body = world.createRigidBody(bd);
    sh.forEach(function (s) {
      let cd;
      if (s.type === 'ball') cd = R.ColliderDesc.ball(s.r);
      else { cd = R.ColliderDesc.capsule(s.hh, s.r); if (s.axis === 'x') cd.setRotation(qAxis(0, 0, 1, -Math.PI / 2)); else if (s.axis === 'z') cd.setRotation(qAxis(1, 0, 0, Math.PI / 2)); }
      cd.setTranslation(s.x, s.y, s.z).setDensity(mass / vol).setFriction(fric).setRestitution(k.capsule ? 0.35 : 0.05);
      world.createCollider(cd, body);
    });
    if (asleep) body.sleep();
    const it = { id: id, kind: kind, body: body };
    items.push(it); return it;
  }
  function clearItems() { items.forEach(function (it) { world.removeRigidBody(it.body); }); items.length = 0; }
  function inPile(x, z, m) { return !(x - m < c.x1 + 1 && z - m < c.z1 + 1); }

  /** A new fill, poured in from above in handfuls and left to settle. The first kinds in `fill` go in first (the bottom). */
  function fresh(seed) {
    clearItems(); setLid(true);
    const rnd = mulberry(seed), list = [];
    cfg.fill.forEach(function (f) { for (let n = 0; n < f[1]; n++) list.push(f[0]); });
    // the first one (the rare slammer) stays first; the rest are shuffled so the pile is mixed
    for (let i = list.length - 1; i > 1; i--) { const j = 1 + Math.floor(rnd() * i); const t = list[i]; list[i] = list[j]; list[j] = t; }
    let id = 0;
    for (let b = 0; b < list.length; b += 8) {
      list.slice(b, b + 8).forEach(function (kind, n) {
        let x, z, tries = 0;
        do { x = g.x0 + 13 + rnd() * (g.x1 - g.x0 - 26); z = g.z0 + 13 + rnd() * (g.z1 - g.z0 - 26); tries++; } while (!inPile(x, z, 13) && tries < 60);
        const q = qMul(qAxis(0, 1, 0, rnd() * 6.283), qAxis(1, 0, 0, (rnd() - 0.5) * 1.2));
        addItem('p' + (seed >>> 0).toString(36) + '-' + (id++), kind, { x: x, y: 14 + n * 3.4, z: z }, q, false);
      });
      for (let s = 0; s < 150; s++) world.step();
    }
    for (let s = 0; s < 300; s++) world.step();
    // anything left leaning on the chute's cover, or that slides into the chute once it is open, goes back on the pile
    for (let pass = 0; pass < 4; pass++) {
      setLid(false);
      items.forEach(function (it) { it.body.wakeUp(); });
      for (let s = 0; s < 150; s++) world.step();
      const stray = items.filter(function (it) { const p = it.body.translation(); return p.y < -1 || (p.x < c.x1 + 1 && p.z < c.z1 + 1); });
      if (!stray.length) break;
      setLid(true);
      stray.forEach(function (it, n) { it.body.setTranslation({ x: 8 + (rnd() - 0.5) * 30, y: 26 + n * 4, z: 62 + (rnd() - 0.5) * 24 }, true); it.body.setLinvel({ x: 0, y: 0, z: 0 }, true); it.body.setAngvel({ x: 0, y: 0, z: 0 }, true); });
      for (let s = 0; s < 240; s++) world.step();
    }
    setLid(false);
    return save();
  }
  function save() {
    return items.map(function (it) { const p = it.body.translation(), q = it.body.rotation(), r = function (v, n) { return Math.round(v * n) / n; };
      return { id: it.id, kind: it.kind, p: [r(p.x, 100), r(p.y, 100), r(p.z, 100)], q: [r(q.x, 1e4), r(q.y, 1e4), r(q.z, 1e4), r(q.w, 1e4)] }; });
  }
  function restore(list) {
    clearItems();
    list.forEach(function (s) { addItem(s.id, s.kind, { x: s.p[0], y: s.p[1], z: s.p[2] }, { x: s.q[0], y: s.q[1], z: s.q[2], w: s.q[3] }, true); });
  }

  // ---------------------------------------------------------------- the play cycle
  const st = { phase: 'idle', t: 0, lift: 0, joy: [0, 0], strong: false, slack: 0, won: [], heldPrev: 0, plays: 0 };
  let events = [], acc = 0, time = 0;
  const maxLen = g.railY - (-g.pivotY + 14.9);      // the prongs' tips on the deck
  function setPhase(p) { st.phase = p; st.t = 0; }
  function start(strongCarry) { if (st.phase !== 'idle') return false; st.strong = !!strongCarry; st.won = []; st.plays++; setPhase('steer'); return true; }
  function drop() { if (st.phase !== 'steer') return false; st.slack = 0; setPhase('down'); return true; }
  function held() {
    const h = head.translation(); let n = 0;
    for (let i = 0; i < items.length; i++) { const p = items[i].body.translation(); if (p.y > 6 && p.y > h.y - 30 && Math.hypot(p.x - h.x, p.z - h.z) < 9) n++; }
    return n;
  }
  function drive(tx, tz, sp, dt) {      // the gantry toward a velocity target, with the motor's ramp
    const ax = cfg.accel * dt;
    car.vx += clamp(tx * sp - car.vx, -ax, ax); car.vz += clamp(tz * sp - car.vz, -ax, ax);
    car.x += car.vx * dt; car.z += car.vz * dt;
    if (car.x < g.xMin) { car.x = g.xMin; car.vx = 0; } if (car.x > g.xMax) { car.x = g.xMax; car.vx = 0; }
    if (car.z < g.zMin) { car.z = g.zMin; car.vz = 0; } if (car.z > g.zMax) { car.z = g.zMax; car.vz = 0; }
  }
  function tick() {
    const dt = DT; st.t += dt; time += dt;
    let jx = 0, jz = 0;
    if (st.phase === 'steer') { jx = st.joy[0]; jz = st.joy[1]; const l = Math.hypot(jx, jz); if (l > 1) { jx /= l; jz /= l; } }
    if (st.phase === 'home') {
      const dx = g.home[0] - car.x, dz = g.home[1] - car.z, d = Math.hypot(dx, dz);
      if (d < 0.15 && Math.hypot(car.vx, car.vz) < 2) { car.vx = car.vz = 0; car.x = g.home[0]; car.z = g.home[1]; events.push({ type: 'home' }); setPhase('settle'); }
      else { const sp = Math.min(cfg.homeSpeed, Math.max(3, d * 5)); drive(dx / d, dz / d, sp, dt); }
    } else drive(jx, jz, cfg.speed, dt);
    carriage.setNextKinematicTranslation({ x: car.x, y: g.railY, z: car.z });

    if (st.phase === 'down') {
      len = Math.min(maxLen, len + cfg.dropSpeed * dt);
      const h = head.translation(), d = g.railY - h.y;
      if (d < len - 0.5) st.slack++; else st.slack = 0;       // the cord has gone slack: the claw is resting on something
      if (st.slack > 8 || len >= maxLen) { events.push({ type: 'touch' }); setGrip(true, 1); events.push({ type: 'close' }); setPhase('grab'); }
    } else if (st.phase === 'grab') {
      if (st.t >= cfg.pickupTime) { len = Math.min(len, g.railY - head.translation().y + 0.2); setPhase('up'); }
    } else if (st.phase === 'up') {
      len = Math.max(g.topLen, len - cfg.liftSpeed * dt);
      if (len <= g.topLen) { events.push({ type: 'top', held: held() }); setPhase('top'); }
    } else if (st.phase === 'top') {
      if (st.t >= cfg.topPause) setPhase('home');
    } else if (st.phase === 'settle') {
      if (st.t >= cfg.homePause) { setGrip(false, 0); events.push({ type: 'open' }); setPhase('release'); }
    } else if (st.phase === 'release') {
      if (st.t >= cfg.openTime) { events.push({ type: 'done', won: st.won.slice() }); setPhase('idle'); }
    }
    // the claw's power: full to pick up and for the pull time of the lift, then down to the carry setting
    if (st.phase === 'up' || st.phase === 'top' || st.phase === 'home' || st.phase === 'settle') {
      st.lift += dt;
      if (!st.strong) { const f = clamp((st.lift - cfg.pullTime) / cfg.rampTime, 0, 1), share = 1 + (cfg.kWeak - 1) * f; if (Math.abs(share - grip) > 0.005) setGrip(true, share); }
    } else st.lift = 0;
    setRope(len);
    world.step();

    // what fell down the chute; what the claw lost on the way
    for (let i = items.length - 1; i >= 0; i--) {
      const it = items[i], p = it.body.translation();
      if (p.y < -g.chuteDepth + 9 && p.x < c.x1 && p.z < c.z1) {
        world.removeRigidBody(it.body); items.splice(i, 1);
        st.won.push({ id: it.id, kind: it.kind }); events.push({ type: 'won', id: it.id, kind: it.kind });
      } else if (p.y < -g.chuteDepth - 20 || !isFinite(p.y)) { world.removeRigidBody(it.body); items.splice(i, 1); }   // never: out of the world
    }
    if (st.phase === 'up' || st.phase === 'top' || st.phase === 'home' || st.phase === 'settle') {
      const h = held(); if (h < st.heldPrev) events.push({ type: 'slip' }); st.heldPrev = h;
    } else st.heldPrev = st.phase === 'grab' ? held() : 0;
  }
  function step(dt) {
    acc += Math.min(dt, 0.1); events = [];
    let n = 0;
    while (acc >= DT && n < 12) { tick(); acc -= DT; n++; }
    if (n === 12) acc = 0;
    return events;
  }

  return {
    world: world, geom: g, cfg: cfg, items: items, head: head, prongs: prongs, car: car, state: st,
    fresh: fresh, save: save, restore: restore, start: start, drop: drop, step: step, held: held,
    joy: function (x, z) { st.joy[0] = x; st.joy[1] = z; },
    len: function () { return len; }, grip: function () { return grip; },
    /** Tests only: puts the gantry at (x, z) with the claw hanging still under it. */
    place: function (x, z) {
      x = clamp(x, g.xMin, g.xMax); z = clamp(z, g.zMin, g.zMax);
      const dx = x - car.x, dz = z - car.z, zero = { x: 0, y: 0, z: 0 };
      [head].concat(prongs.map(function (p) { return p.body; })).forEach(function (b) { const t = b.translation(); b.setTranslation({ x: t.x + dx, y: t.y, z: t.z + dz }, true); b.setLinvel(zero, true); b.setAngvel(zero, true); });
      car.x = x; car.z = z; car.vx = car.vz = 0; carriage.setTranslation({ x: x, y: g.railY, z: z }, true);
    },
    busy: function () { return st.phase !== 'idle' && st.phase !== 'steer'; }
  };
}
