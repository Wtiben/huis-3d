// Builds the static site in site/: the house model (shared), per design in ontwerpen/ its furnishing model and a
// thumbnail, the floor plan and the dashboard.  Usage: node build-site.mjs [--force] [--no-thumbs] [--pages-only] [id ...]
//   --pages-only  only regenerate the pages, designs.json and floor plan (no Blender); used by dev.mjs
//   --no-thumbs   skip the thumbnails (Edge); used by dev.mjs
//
// The house (plattegrond/plattegrond.json) is built once into site/huis/model.glb. A design's "inrichting"
// (kitchen, tiles, models) goes into site/designs/<id>/inrichting.glb; "extends": "<id>" starts from another
// design's inrichting and lays its own over it (objects merge, arrays replace). Parts whose input and build
// scripts did not change since the last build are skipped.
//
// Needs Blender (BLENDER env var, or the newest one in Program Files) and, for thumbnails, Microsoft Edge
// (EDGE env var, or the default install path). Without Edge the thumbnails are skipped.
import { createHash } from "node:crypto";
import { execFile, execFileSync } from "node:child_process";
import { promisify } from "node:util";
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { startServer } from "./static-server.mjs";

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const PLAN_DIR = path.join(ROOT, "plattegrond");
const SITE = path.join(ROOT, "site");
const args = process.argv.slice(2);
const force = args.includes("--force");
const only = args.filter((a) => !a.startsWith("--"));
const pagesOnly = args.includes("--pages-only");
const noThumbs = args.includes("--no-thumbs") || pagesOnly;

function findBlender() {
  if (process.env.BLENDER) return process.env.BLENDER;
  if (process.platform !== "win32") return "blender";
  const base = path.join(process.env.ProgramFiles ?? "C:\\Program Files", "Blender Foundation");
  const versions = existsSync(base) ? readdirSync(base).filter((d) => /^Blender \d/.test(d)) : [];
  versions.sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));
  if (!versions.length) throw new Error("Blender niet gevonden; zet BLENDER naar blender.exe");
  return path.join(base, versions.at(-1), "blender.exe");
}

function findEdge() {
  if (process.env.EDGE) return process.env.EDGE;
  const p = path.join(process.env["ProgramFiles(x86)"] ?? "C:\\Program Files (x86)", "Microsoft", "Edge", "Application", "msedge.exe");
  return existsSync(p) ? p : null;
}

const isObj = (v) => v && typeof v === "object" && !Array.isArray(v);
function merge(base, patch) {
  if (!isObj(base) || !isObj(patch)) return structuredClone(patch);
  const out = structuredClone(base);
  for (const [k, v] of Object.entries(patch)) out[k] = isObj(v) && isObj(out[k]) ? merge(out[k], v) : structuredClone(v);
  return out;
}

const base = JSON.parse(readFileSync(path.join(PLAN_DIR, "plattegrond.json"), "utf8"));
delete base._info; // working notes, not for the site
const ASSET_DIR = path.join(ROOT, "assets", "models");
const scripts = ["blender_import.py", "build_model.py", "detail.py", "inrichting.py"]
  .map((f) => readFileSync(path.join(PLAN_DIR, f), "utf8")).join("\n");
// downloaded models by name and size: part of every furnishing's hash
const assetsHash = existsSync(ASSET_DIR)
  ? readdirSync(ASSET_DIR).map((f) => `${f}:${statSync(path.join(ASSET_DIR, f)).size}`).join(",") : "";
const sha = (...parts) => parts.reduce((h, p) => h.update(p), createHash("sha256")).digest("hex");

const raw = Object.fromEntries(readdirSync(path.join(ROOT, "ontwerpen"))
  .filter((f) => f.endsWith(".json"))
  .map((f) => [path.basename(f, ".json"), JSON.parse(readFileSync(path.join(ROOT, "ontwerpen", f), "utf8"))]));
function inrichtingOf(id, seen = []) {
  const d = raw[id];
  if (!d) throw new Error(`ontwerp "${seen.at(-1)}" bouwt voort op onbekend ontwerp "${id}"`);
  if (seen.includes(id)) throw new Error(`kringverwijzing in "extends": ${[...seen, id].join(" -> ")}`);
  const parent = d.extends ? inrichtingOf(d.extends, [...seen, id]) : {};
  return merge(parent, d.inrichting ?? {});
}
const designs = Object.entries(raw).map(([id, d]) => ({ id, ...d }))
  .sort((a, b) => (a.order ?? 0) - (b.order ?? 0) || a.id.localeCompare(b.id));

mkdirSync(path.join(SITE, "designs"), { recursive: true });
mkdirSync(path.join(SITE, "huis"), { recursive: true });
const blender = findBlender();
const tmp = path.join(tmpdir(), "huis-site-build");
mkdirSync(tmp, { recursive: true });
const built = [];
const rooms = base.rooms.filter((r) => !r.hideLabel && r.name).map(({ name, rect }) => ({ name, rect }));

function blenderBuild(part, planFile, inrFile, outFile) {
  execFileSync(blender, ["-b", "--factory-startup", "--python", path.join(PLAN_DIR, "build_model.py")], {
    env: { ...process.env, HUIS_PART: part, HUIS_PLAN: planFile, HUIS_INRICHTING: inrFile, HUIS_OUT: outFile },
    stdio: ["ignore", "ignore", "inherit"],
  });
  if (!existsSync(outFile)) throw new Error(`Blender schreef geen ${outFile}`);
}
const fresh = (file, hashFile, hash) => !force && existsSync(file) && existsSync(hashFile) && readFileSync(hashFile, "utf8") === hash;

// ---------------------------------------------------------------- the house, shared by every design
const planFile = writeTmp("_huis.json", JSON.stringify(base, null, 2));
const basisInr = writeTmp("_basis-inrichting.json", JSON.stringify(raw.basis ? inrichtingOf("basis") : {}));
const huisHash = sha(JSON.stringify(base), scripts);
const huisGlb = path.join(SITE, "huis", "model.glb");
let houseRebuilt = false;
if (!pagesOnly && !fresh(huisGlb, path.join(SITE, "huis", "build.hash"), huisHash)) {
  console.log("huis: model bouwen…");
  blenderBuild("huis", planFile, basisInr, huisGlb);
  writeFileSync(path.join(SITE, "huis", "build.hash"), huisHash);
  houseRebuilt = true;
} else if (!pagesOnly) console.log("huis: ongewijzigd, overgeslagen");

// ---------------------------------------------------------------- per design: its furnishing
for (const d of designs) {
  if (!/^[a-z0-9-]+$/.test(d.id)) throw new Error(`ontwerp-id "${d.id}": alleen a-z, 0-9 en -`);
  const out = path.join(SITE, "designs", d.id);
  mkdirSync(out, { recursive: true });
  rmSync(path.join(out, "model.glb"), { force: true }); // from before the house/furnishing split
  rmSync(path.join(out, "plattegrond.svg"), { force: true });
  const inr = JSON.stringify(inrichtingOf(d.id), null, 2);
  const hash = sha(inr, scripts, assetsHash, JSON.stringify(d.thumb ?? null));
  const glb = path.join(out, "inrichting.glb");
  writeFileSync(path.join(out, "design.json"), JSON.stringify({ id: d.id, name: d.name, description: d.description ?? "", rooms, cam: d.thumb?.cam ?? null }, null, 2));

  if (pagesOnly || (only.length && !only.includes(d.id)) || fresh(glb, path.join(out, "build.hash"), hash)) {
    if (!pagesOnly) console.log(`${d.id}: ongewijzigd, overgeslagen`);
    if (houseRebuilt) built.push(d.id); // thumbnail shows the house too
  } else {
    console.log(`${d.id}: inrichting bouwen…`);
    blenderBuild("inrichting", planFile, writeTmp(`${d.id}.json`, inr), glb);
    writeFileSync(path.join(out, "build.hash"), hash);
    built.push(d.id);
  }
}

function writeTmp(name, json) {
  const f = path.join(tmp, name);
  writeFileSync(f, json);
  return f;
}

// one floor plan for the whole site: the rooms are the same in every design
execFileSync(process.execPath, [path.join(PLAN_DIR, "render-svg.mjs"), planFile, path.join(SITE, "plattegrond.svg")]);

// pages: the viewer from the shared template (site mode: nothing embedded), and the dashboard
const viewer = readFileSync(path.join(PLAN_DIR, "viewer.template.html"), "utf8")
  .replace("__GLB__", "").replace("__ROOMS__", "null");
writeFileSync(path.join(SITE, "viewer.html"), viewer);
cpSync(path.join(ROOT, "web", "index.html"), path.join(SITE, "index.html"));
writeFileSync(path.join(SITE, ".nojekyll"), "");
writeFileSync(path.join(SITE, "designs.json"), JSON.stringify(designs.map((d) => ({
  id: d.id, name: d.name, description: d.description ?? "",
})), null, 2));

// drop designs that no longer exist
for (const dir of readdirSync(path.join(SITE, "designs"))) {
  if (!designs.some((d) => d.id === dir)) rmSync(path.join(SITE, "designs", dir), { recursive: true, force: true });
}

// thumbnails of rebuilt (or missing) designs, rendered by the real viewer in headless Edge
const edge = findEdge();
const needThumb = noThumbs ? [] : designs.filter((d) => built.includes(d.id) || !existsSync(path.join(SITE, "designs", d.id, "thumb.png")));
if (needThumb.length && !edge) console.log("Edge niet gevonden: geen thumbnails");
if (needThumb.length && edge) {
  const server = await startServer(SITE);
  const { port } = server.address();
  for (const d of needThumb) {
    const shot = path.join(SITE, "designs", d.id, "thumb.png");
    const url = `http://127.0.0.1:${port}/viewer.html?d=${d.id}&thumb${d.thumb?.cam ? `#cam=${d.thumb.cam.join(",")}` : ""}`;
    // Headless Edge sometimes takes the screenshot before the model is in (the "Model laden…" screen is a small,
    // nearly empty PNG): check the size and try again, a few times.
    let ok = false;
    for (let attempt = 1; attempt <= 4 && !ok; attempt++) {
      rmSync(shot, { force: true });
      // async: Edge fetches the page from the server running in this very process, so we must not block it
      await promisify(execFile)(edge, ["--headless", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--hide-scrollbars",
        `--user-data-dir=${path.join(tmp, "edge")}`, `--screenshot=${shot}`, "--window-size=960,640",
        "--virtual-time-budget=60000", url], { timeout: 180000 }).catch(() => {});
      ok = existsSync(shot) && statSync(shot).size > 40000;
    }
    console.log(`${d.id}: thumbnail ${ok ? "gemaakt" : "MISLUKT (model niet op tijd geladen)"}`);
  }
  server.close();
}
console.log(`Site klaar in ${SITE}  (bekijken: node serve.mjs)`);
