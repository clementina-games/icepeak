// Plays ICE PEAK in the headless emulator like a player would, to see how the
// game holds up: climbs floor by floor (through a gap, or breaking one), swings
// at enemies in reach, and logs what happens. Screenshots go to <out>.
//
//   node tools/play.mjs <sd folder> <icepeak.lbl> <out> [seconds] [--idle]
//
// --idle stands still on the first floor (to watch the enemies come).
// --spike climbs to floor 1, then stands under the ice spike hanging over it
// and expects it to fall on the hero.
// PROFILE=1 also times the main loop's parts every 3 s (slower).
// SDK=<path> points at clementina-sdk (default: the one beside games/).
// CLEMENTINA_EMULATOR=<path> picks the emulator (default: the installed one).
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const sdk = process.env.SDK ?? resolve(dirname(fileURLToPath(import.meta.url)), '../../../clementina-sdk');
const {startEmulatorProcess} = await import(join(sdk, 'packages/emulator-client/dist/node.js'));
const [sd, lblPath, out = 'play', secs = '90'] = process.argv.slice(2);
const idle = process.argv.includes('--idle');
const spikeTest = process.argv.includes('--spike') && {last: null};
mkdirSync(out, {recursive: true});
const L = {};
for (const line of readFileSync(lblPath, 'utf8').split('\n')) {
  const m = line.match(/^al ([0-9A-F]+) \.(\w+)$/);
  if (m) L[m[2]] = parseInt(m[1], 16);
}
const K = {LEFT: 0x50, RIGHT: 0x4f, Z: 0x1d, X: 0x1b, ENTER: 0x28};
const sleep = ms => new Promise(r => setTimeout(r, ms));
const emu = await startEmulatorProcess({executable: process.env.CLEMENTINA_EMULATOR, sdRoot: resolve(sd), realtime: {speedMhz: Number(process.env.MHZ ?? 1.2)}});
const c = emu.client;
const held = new Set();
async function key(k, down) {
  if (down === held.has(k)) return;
  down ? held.add(k) : held.delete(k);
  await c.setHidUsage(7, K[k], down);
}
async function tap(k, ms = 50) { await key(k, true); await sleep(ms); await key(k, false); }
const w16 = (b, i) => b[i] | (b[i + 1] << 8);
const s16 = v => (v & 0x8000 ? v - 0x10000 : v);
async function read() {
  const v = await c.readMemory(L.state, L.late - L.state + 1);
  const at = name => L[name] - L.state;
  const e = await c.readMemory(L.e_state, 6 * 5);
  return {
    state: v[at('state')], hx: w16(v, at('hx')), hy: w16(v, at('hy')), vy: s16(w16(v, at('vy'))),
    ground: v[at('on_ground')], lives: v[at('lives')], floor: v[at('best_floor')], score: w16(v, at('score')) * 10,
    camY: w16(v, at('cam_y')), swing: v[at('swing')], invuln: v[at('invuln')], late: v[at('late')],
    enemies: [0, 1, 2, 3, 4, 5].map(i => ({s: e[i], x: e[6 + i] | (e[12 + i] << 8), y: e[18 + i] | (e[24 + i] << 8)})).filter(x => x.s),
  };
}
async function grid() {
  const g = await c.readMemory(L.BG_MOUNTAIN_CELLS, 40 * 80);
  return (col, row) => (col < 0 || col > 39 || row < 0 || row > 79 ? 0x20 : g[row * 40 + col]);
}
let shots = 0;
async function shot(name) {
  await c.pause();
  writeFileSync(join(out, `${String(shots++).padStart(2, '0')}-${name}.video.bin`), Buffer.from(await c.video()));
  await c.run();
}
// Profiling: breakpoints at the start of each part of a frame; the cycles
// between hits are what each part costs. Returns the worst of `frames` frames.
const PARTS = ['frame_work', 'update_hero', 'update_camera', 'spawn', 'update_enemies', 'check_summit', 'frame_top'];
const worst = {};
async function profile(frames = 6) {
  const addrs = PARTS.map(p => L[p]);
  for (const a of addrs) await c.addBreakpoint(a);
  let lastPart = null, lastCycles = 0n, seen = 0;
  const cost = {};
  try {
    while (seen < frames * PARTS.length) {
      if (lastPart) await c.stepInstruction();   // off the breakpoint we stopped at
      let st = await c.run();
      for (let n = 0; n < 400 && st.running; n++) { await sleep(5); st = await c.executionState(); }
      const part = PARTS[addrs.indexOf(st.pc)];
      if (!part) break;
      const cyc = BigInt(st.cycles);
      if (lastPart && part !== 'frame_work') {
        const key = lastPart === 'frame_work' ? 'frame (draw, hud)' : lastPart;
        cost[key] = Math.max(cost[key] ?? 0, Number(cyc - lastCycles));
      }
      lastPart = part; lastCycles = cyc; seen++;
    }
  } finally {
    for (const a of addrs) await c.removeBreakpoint(a);
    await c.run();
  }
  const total = Object.values(cost).reduce((a, b) => a + b, 0);
  for (const [k, v] of Object.entries(cost)) worst[k] = Math.max(worst[k] ?? 0, v);
  return {total, cost};
}
const log = (...a) => console.log(`[${((Date.now() - t0) / 1000).toFixed(1)}s]`, ...a);
const t0 = Date.now();
const SOLID = 0x30; // HIT_ICE | HIT_SOLID, read from the build below
try {
  await c.launchBoot();
  await sleep(2500);
  await shot('title');
  await tap('ENTER');
  await sleep(1200);
  let lastState = 1, lastProfile = Date.now(), last = await read(), lastFloor = 0, lastLives = last.lives, stuck = 0, lastY = last.hy, plan = null;
  log('start', JSON.stringify({x: last.hx, y: last.hy, lives: last.lives}));
  while (Date.now() - t0 < Number(secs) * 1000) {
    const s = await read();
    if (s.state === 2 && lastState !== 2) { log('MISS', JSON.stringify({x: s.hx, y: s.hy, vy: s.vy, camY: s.camY, floor: s.floor, enemies: s.enemies})); await shot('miss'); plan = null; if (spikeTest) { log(spikeTest.last === 'falling' ? 'PASS: the falling spike killed the hero' : 'the hero died some other way'); break; } }
    lastState = s.state;
    if (s.floor !== lastFloor) { log('floor', s.floor, 'score', s.score, 'late', s.late); lastFloor = s.floor; if (s.floor % 3 === 0) await shot('floor' + s.floor); }
    if (s.state === 3) { log('WON', JSON.stringify({score: s.score, late: s.late})); await sleep(600); await shot('won'); break; }
    if (s.state === 4) { log('GAME OVER', JSON.stringify({floor: s.floor, score: s.score})); await sleep(600); await shot('over'); break; }
    if (s.state !== 1) { await key('LEFT', false); await key('RIGHT', false); await sleep(100); continue; }
    if (idle) { await sleep(100); continue; }
    // --spike: on floor 1, go and stand under the spike that hangs over it.
    if (spikeTest && s.ground && s.hy === 560) {
      const sp = s.enemies.find(e => e.s >= 5 && e.y < s.hy && s.hy - e.y < 48);
      if (sp) {
        await key('LEFT', sp.x < s.hx - 1); await key('RIGHT', sp.x > s.hx + 1);
        if (Math.abs(sp.x - s.hx) <= 1) { await key('LEFT', false); await key('RIGHT', false); }
        const tag = {5: 'forming', 6: 'grown', 7: 'shaking', 8: 'falling'}[sp.s];
        if (tag !== spikeTest.last) { spikeTest.last = tag; log('spike', tag, JSON.stringify({hero: [s.hx, s.hy], spike: sp})); await shot('spike-' + tag); }
        await sleep(30);
        continue;
      }
    }
    // Enemies in reach on my level: face them and swing.
    // Marmots and birds only: an ice spike can't be hammered from below or beside it.
    const near = s.enemies.find(e => (e.s === 1 || e.s === 2) && Math.abs(e.y - s.hy) < 14 && Math.abs(e.x - s.hx) < 22);
    if (near && s.ground && !s.swing) {
      await key('LEFT', near.x < s.hx); await key('RIGHT', near.x >= s.hx);
      await sleep(20); await key('LEFT', false); await key('RIGHT', false);
      await tap('X');
      log('swing at', near.s === 2 ? 'bird' : near.s === 4 ? 'prize' : 'marmot', near.x - s.hx);
      await sleep(150);
      continue;
    }
    if (process.env.PROFILE && Date.now() - lastProfile > 3000) {
      lastProfile = Date.now();
      const p = await profile();
      if (p.total > 16000) log('profile: long frame', p.total, 'cycles', JSON.stringify(p.cost));
    }
    const at = await grid();
    const row = s.hy >> 3;               // the cells under the feet
    if (s.ground) {
      // The prize: walk to it, jumping gaps.
      const prize = s.enemies.find(e => e.s === 4 && Math.abs(e.y - s.hy) < 8);
      if (prize) {
        const dir = prize.x < s.hx ? -1 : 1, ahead = (s.hx + dir * 8) >> 3;
        await key('LEFT', dir < 0); await key('RIGHT', dir > 0);
        if (!(at(ahead, row) & SOLID)) { await tap('Z', 60); await sleep(500); } else await sleep(60);
        continue;
      }
      const above = row - 6;
      // A gap of two cells above, and the floor I can walk to under it.
      let best = null;
      for (let col = 2; col < 37; col++) {
        if (at(col, above) & SOLID || at(col + 1, above) & SOLID) continue;
        // something to land on beside it
        if (!(at(col - 1, above) & SOLID) && !(at(col + 2, above) & SOLID)) continue;
        // walkable: my floor solid from me to there
        const from = Math.min(s.hx >> 3, col), to = Math.max(s.hx >> 3, col + 1);
        let ok = true;
        for (let k = from; k <= to; k++) if (!(at(k, row) & SOLID)) ok = false;
        if (!ok) continue;
        const d = Math.abs((col + 1) * 8 - s.hx);
        if (!best || d < best.d) best = {col, d};
      }
      if (above < 18) best = null;
      const target = best ? (best.col + 1) * 8 : null;
      if (target !== null && Math.abs(target - s.hx) > 1) {
        await key('LEFT', target < s.hx); await key('RIGHT', target > s.hx);
        plan = 'walk to gap';
      } else {
        await key('LEFT', false); await key('RIGHT', false);
        if (target === null) {
          // No gap: break one overhead, at a cell edge so the head takes two.
          // the nearest pair of breakable cells overhead
          let edge = null;
          for (let d = 0; d < 36 && edge === null; d++)
            for (const col of [(s.hx >> 3) + d, (s.hx >> 3) - d])
              if (col > 2 && col < 37 && (at(col - 1, row - 6) & 0x10) && (at(col, row - 6) & 0x10) && (at(col - 1, row) & SOLID) && (at(col, row) & SOLID)) { edge = col * 8; break; }
          if (edge === null) edge = (s.hx + 4) & ~7;
          if (Math.abs(edge - s.hx) > 1) {
            const dir = edge < s.hx ? -1 : 1, ahead = (s.hx + dir * 8) >> 3;
            await key('LEFT', dir < 0); await key('RIGHT', dir > 0);
            if (!(at(ahead, row) & SOLID)) { await tap('Z', 60); await sleep(500); }   // a gap: jump it
            else await sleep(Math.abs(edge - s.hx) > 4 ? 40 : 15);
            await key('LEFT', false); await key('RIGHT', false); continue;
          }
          plan = 'break';
        } else plan = 'climb';
        await tap('Z', 60);
        // Rising: once the feet clear the floor above, step onto it.
        const floorTop = (row - 6) * 8, start = Date.now();
        while (Date.now() - start < 1600) {
          const r = await read();
          if (r.state !== 1) break;
          if (plan === 'climb' && r.hy < floorTop) {
            const left = (at((r.hx >> 3) - 2, row - 6) & SOLID) ? 'LEFT' : 'RIGHT';
            await key(left, true);
          }
          if (r.ground && Date.now() - start > 200) break;
          await sleep(15);
        }
        await key('LEFT', false); await key('RIGHT', false);
      }
    }
    if (s.hy === lastY && s.ground) { if (++stuck === 120) { log('stuck', JSON.stringify({x: s.hx, y: s.hy, plan})); await shot('stuck'); } }
    else stuck = 0;
    lastY = s.hy;
    await sleep(25);
  }
  const s = await read();
  log('worst parts', JSON.stringify(worst));
  log('end', JSON.stringify({state: s.state, floor: s.floor, lives: s.lives, score: s.score, late: s.late}));
  await shot('end');
} finally {
  await emu.close();
}
