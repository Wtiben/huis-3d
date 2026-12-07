// Tekent plattegrond.json als plattegrond.svg.  Gebruik: node render-svg.mjs [plan.json] [uit.svg]
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const dir = path.dirname(fileURLToPath(import.meta.url));
const [inFile, outFile] = [process.argv[2] ?? path.join(dir, "plattegrond.json"), process.argv[3] ?? path.join(dir, "plattegrond.svg")];
const plan = JSON.parse(readFileSync(inFile, "utf8"));

const pad = 80;
const xs = plan.walls.flatMap((w) => [w.from[0], w.to[0]]);
const ys = plan.walls.flatMap((w) => [w.from[1], w.to[1]]);
const minX = Math.min(...xs) - pad, minY = Math.min(...ys) - pad;
const W = Math.max(...xs) - minX + pad, H = Math.max(...ys) - minY + pad + 40;

const out = [];
const add = (s) => out.push(s);

// Rooms
for (const r of plan.rooms) {
  const [x1, y1, x2, y2] = r.rect;
  const fill = r.floor === "laminaat" ? "#e2dfda" : r.floor === "beton" ? "#e6e6e3" : r.floor?.startsWith("zwart") ? "#d4d8dc" : r.floor === "?" ? "#f4f1ea" : "#efe3d3";
  add(`<rect x="${x1}" y="${y1}" width="${x2 - x1}" height="${y2 - y1}" fill="${fill}"/>`);
  if (r.hideLabel) continue;
  const [cx, cy] = r.labelAt ?? [(x1 + x2) / 2, (y1 + y2) / 2];
  const small = x2 - x1 < 130 ? ` style="font-size:12px"` : "";
  add(`<text x="${cx}" y="${cy - 6}" class="room"${small}>${r.name}</text>`);
  add(`<text x="${cx}" y="${cy + 14}" class="dim">${x2 - x1} × ${y2 - y1}</text>`);
  add(`<text x="${cx}" y="${cy + 30}" class="note">${r.certainty}</text>`);
}

// Fixtures
for (const f of plan.fixtures) {
  const [x1, y1, x2, y2] = f.rect;
  add(`<rect x="${x1}" y="${y1}" width="${x2 - x1}" height="${y2 - y1}" class="fix"><title>${f.name}</title></rect>`);
}

// Stairs: outline, one line per step, arrow pointing up the stairs
for (const s of plan.stairs ?? []) {
  const [x1, y1, x2, y2] = s.rect;
  const along = s.up.endsWith("y");
  const win = s.winders ?? [];
  if (along && win.length) {
    // bottom steps fan out towards the hall side (smaller x): outline follows the bottom step's nosing
    const xa = x1 - (s.bottomWiden ?? 0);
    const [hw, ww] = s.windTo === "wall" ? [0, win[0]] : [win[0], 0]; // pull-forward at hall / wall side
    add(`<polygon points="${xa},${y1 - hw} ${x2},${y1 - ww} ${x2},${y2} ${xa},${y2}" class="stair"><title>${s.name}</title></polygon>`);
  } else {
    add(`<rect x="${x1}" y="${y1}" width="${x2 - x1}" height="${y2 - y1}" class="stair"><title>${s.name}</title></rect>`);
  }
  for (let i = 1; i < s.steps; i++) {
    if (along && i < win.length) {
      const y = y1 + (i / s.steps) * (y2 - y1), xa = x1 - (i < (s.bottomSteps ?? 0) ? s.bottomWiden ?? 0 : 0);
      const [hw, ww] = s.windTo === "wall" ? [0, win[i]] : [win[i], 0];
      add(`<line x1="${xa}" y1="${y - hw}" x2="${x2}" y2="${y - ww}" class="step"/>`);
      continue;
    }
    const f = i / s.steps;
    add(along
      ? `<line x1="${x1}" y1="${y1 + f * (y2 - y1)}" x2="${x2}" y2="${y1 + f * (y2 - y1)}" class="step"/>`
      : `<line x1="${x1 + f * (x2 - x1)}" y1="${y1}" x2="${x1 + f * (x2 - x1)}" y2="${y2}" class="step"/>`);
  }
  const cx = (x1 + x2) / 2, cy = (y1 + y2) / 2;
  const [ax, ay, bx, by] = along
    ? [cx, s.up[0] === "+" ? y1 + 20 : y2 - 20, cx, s.up[0] === "+" ? y2 - 20 : y1 + 20]
    : [s.up[0] === "+" ? x1 + 20 : x2 - 20, cy, s.up[0] === "+" ? x2 - 20 : x1 + 20, cy];
  add(`<line x1="${ax}" y1="${ay}" x2="${bx}" y2="${by}" class="arrow" marker-end="url(#arr)"/>`);
}

// Walls with openings cut out
for (const w of plan.walls) {
  const [ax, ay] = w.from, [bx, by] = w.to;
  const len = Math.hypot(bx - ax, by - ay);
  const ux = (bx - ax) / len, uy = (by - ay) / len;
  const nx = -uy * (w.thickness / 2), ny = ux * (w.thickness / 2);
  // openings[].at is the absolute x (horizontal wall) or y (vertical wall) where the opening starts
  const ops = (w.openings ?? []).slice().sort((a, b) => a.at - b.at);
  const base = Math.abs(ux) > Math.abs(uy) ? ax : ay;
  const segs = [];
  let t = 0;
  for (const o of ops) {
    const os = o.at - base; // distance along the wall from its start
    segs.push([t, os]);
    t = os + o.width;
    const px = ax + ux * os, py = ay + uy * os;
    const qx = px + ux * o.width, qy = py + uy * o.width;
    const cls = o.type === "window" ? "win" : o.type === "passage" ? "pass" : o.assumed ? "door assumed" : "door";
    add(`<line x1="${px}" y1="${py}" x2="${qx}" y2="${qy}" class="${cls}"><title>${o.label}</title></line>`);
    if (o.type === "door") {
      const lx = (nx * 2) / w.thickness * o.width, ly = (ny * 2) / w.thickness * o.width;
      const sweep = lx * (qy - py) - ly * (qx - px) > 0 ? 1 : 0;
      add(`<path d="M ${px} ${py} L ${px + lx} ${py + ly} A ${o.width} ${o.width} 0 0 ${sweep} ${qx} ${qy}" class="swing ${o.assumed ? "assumed" : ""}"/>`);
    }
  }
  segs.push([t, len]);
  for (const [s, e] of segs) {
    if (e - s <= 0) continue;
    const p1 = [ax + ux * s, ay + uy * s], p2 = [ax + ux * e, ay + uy * e];
    add(`<polygon points="${p1[0] + nx},${p1[1] + ny} ${p2[0] + nx},${p2[1] + ny} ${p2[0] - nx},${p2[1] - ny} ${p1[0] - nx},${p1[1] - ny}" class="wall"><title>${w.id}</title></polygon>`);
  }
}

// Measured dimensions
for (const d of plan.dimensions ?? []) {
  const [x1, y1] = d.from, [x2, y2] = d.to;
  const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
  const vertical = x1 === x2;
  const tx = vertical ? mx - 5 : mx, ty = vertical ? my : my - 5;
  add(`<g class="measured"><line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/>` +
    `<text x="${tx}" y="${ty}"${vertical ? ` transform="rotate(-90 ${tx} ${ty})"` : ""}>${d.label}</text></g>`);
}

add(`<text x="${minX + 20}" y="${minY + 30}" class="compass">↑ straat (voorgevel)</text>`);
add(`<text x="${minX + 20}" y="${minY + H - 20}" class="compass">↓ tuin</text>`);

const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${minX} ${minY} ${W} ${H}" width="${W * 1.2}" height="${H * 1.2}" font-family="Segoe UI, Arial, sans-serif">
<style>
  .wall { fill: #2b2b2b; }
  .win { stroke: #3a8ee6; stroke-width: 8; }
  .door { stroke: #b07a2a; stroke-width: 4; }
  .pass { stroke: #999; stroke-width: 2; stroke-dasharray: 6 6; }
  .assumed { stroke-dasharray: 8 6; opacity: .7; }
  .swing { stroke: #b07a2a; stroke-width: 2; fill: none; }
  .fix { fill: #9aa3ad; opacity: .6; }
  .room { font-size: 17px; font-weight: 600; text-anchor: middle; fill: #222; }
  .dim { font-size: 14px; text-anchor: middle; fill: #444; }
  .note { font-size: 11px; text-anchor: middle; fill: #888; font-style: italic; }
  .measured line { stroke: #d33; stroke-width: 2; }
  .measured text { fill: #d33; font-size: 13px; text-anchor: middle; font-weight: 600; }
  .compass { font-size: 15px; fill: #555; }
  .stair { fill: #fff; stroke: #777; stroke-width: 1.5; }
  .step { stroke: #999; stroke-width: 1; }
  .arrow { stroke: #555; stroke-width: 2; }
</style>
<defs><marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#555"/></marker></defs>
<rect x="${minX}" y="${minY}" width="${W}" height="${H}" fill="#fff"/>
${out.join("\n")}
</svg>`;
writeFileSync(outFile, svg);
console.log(`${path.basename(outFile)} geschreven`);
