// The CLAW page end to end in a browser: a token, a play left to the clock, wins, the wallet, the bag, the saved pile.
// Serve prototypes/godot-mall/play/ (python3 -m http.server 8765) and run:
//   PLAYWRIGHT=/path/to/playwright/index.mjs BASE=http://localhost:8765 node tests/unit/claw/page_test.mjs
const { chromium } = await import(process.env.PLAYWRIGHT || 'playwright');
const BASE = process.env.BASE || 'http://localhost:8765';
import assert from 'assert';
const b = await chromium.launch({ args: ['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'] });
const ctx = await b.newContext({ viewport: { width: 960, height: 600 } });
const p = await ctx.newPage(); const errs = [];
p.on('pageerror', e => errs.push(e.message)); p.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
const open = async () => { await p.goto(BASE + '/claw.html?test=1&machine=2&year=1995&name=LUCKY%20GRAB'); await p.waitForFunction(() => window.__claw, null, { timeout: 120000 }); };
await open();
const st = () => p.evaluate(() => { const c = window.__claw; return { money: c.BANK.money(), tix: c.BANK.tickets(1995), inbox: c.BANK.inbox(1995), inv: c.inventory().length, mode: c.ST.mode, n: c.sim.items.length, pile: c.pile().items.length, since: c.pile().sinceWin, plays: c.pile().plays }; });
let s0 = await st(); console.log('start', JSON.stringify(s0)); assert.equal(s0.money, 10000); assert.equal(s0.n, 29);
// a play that is left to the clock: the claw drops by itself at home (into the chute: nothing to grab)
await p.evaluate(() => { const c = window.__claw; c.start(); });
let s1 = await st(); assert.equal(s1.money, 9975); assert.equal(s1.mode, 'play'); assert.equal(s1.plays, 1);
await p.evaluate(() => { const c = window.__claw; c.ST.t0 -= 31000; c.advance(0.1); });
assert.equal((await st()).mode, 'drop');
let ph = await p.evaluate(() => { const c = window.__claw; let n = 0; while (c.ST.mode !== 'over' && n++ < 60) c.advance(0.5); return c.ST.mode; });
assert.equal(ph, 'over'); let s2 = await st(); console.log('after clock drop', JSON.stringify(s2)); assert.equal(s2.since, 1);
// forced-strong plays at exposed prizes until one is won
let won = null, tries = 0;
while (!won && tries < 12) {
  tries++;
  won = await p.evaluate(() => { const c = window.__claw, s = c.sim; c.pile().sinceWin = 10;
    const tg = s.items.map(i => ({ k: i.kind, c: i.body.worldCom() })); const tops = tg.filter(a => !tg.some(b => b !== a && Math.hypot(a.c.x - b.c.x, a.c.z - b.c.z) < 9 && b.c.y > a.c.y + 0.5));
    const t = tops[Math.floor(Math.random() * tops.length)];
    c.start(); s.place(t.c.x, t.c.z); c.advance(0.4); c.drop(); let n = 0; while (c.ST.mode !== 'over' && n++ < 80) c.advance(0.5);
    return c.ST.won.length ? c.ST.won[0] : null; });
}
const s3 = await st(); console.log('won', JSON.stringify(won), 'after', tries, 'plays', JSON.stringify(s3));
assert.ok(won, 'no win in 12 strong plays');
assert.equal(s3.money, 9975 - 25 * tries); assert.equal(s3.n, 28); assert.equal(s3.pile, 28); assert.equal(s3.since, 0); assert.equal(s3.inv, 1);
if (won.tickets) assert.equal(s3.tix, won.tickets); else { assert.equal(s3.inbox.length, 1); assert.ok(/^pc_claw_/.test(s3.inbox[0].item)); }
// the pile is where it was left after a reload
const before = await p.evaluate(() => JSON.stringify(window.__claw.sim.save()));
await open(); const after = await p.evaluate(() => JSON.stringify(window.__claw.sim.save()));
assert.equal(before, after); assert.equal((await st()).money, s3.money);
// broke: no play
await p.evaluate(() => { localStorage.setItem('mall.money', '10'); const c = window.__claw; c.start(); });
assert.equal((await st()).mode, 'title'); assert.equal((await st()).money, 10);
// frame cost (software GL here, so only the physics and scene update are meaningful)
const ms = await p.evaluate(() => { const c = window.__claw; localStorage.setItem('mall.money', '5000'); c.start(); c.sim.joy(1, 1); const t = performance.now(); for (let i = 0; i < 300; i++) c.sim.step(1 / 60); return (performance.now() - t) / 300; });
console.log('physics per 60 Hz frame (2 steps), ms:', ms.toFixed(3));
console.log('page errors:', errs.filter(e => !/favicon/.test(e)).length, errs.slice(0, 3));
assert.equal(errs.filter(e => !/favicon|404/.test(e)).length, 0);
console.log('E2E OK'); await b.close();
