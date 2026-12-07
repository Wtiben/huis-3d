// Builds the static site in site/: a dashboard plus, per design in ontwerpen/, a 3D model, a floor plan and a
// thumbnail.  Usage: node build-site.mjs [--force] [id ...]
//
// A design is plattegrond/plattegrond.json with the design's "patch" laid over it (objects merge, arrays replace).
// Designs whose merged plan and build scripts did not change since the last build are skipped.
//
// Needs Blender (BLENDER env var, or the newest one in Program Files) and, for thumbnails, Microsoft Edge
// (EDGE env var, or the default install path). Without Edge the thumbnails are skipped.
import { createHash } from "node:crypto";
import { execFile, execFileSync } from "node:child_process";
import { promisify } from "node:util";
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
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
const scriptHash = ["blender_import.py", "build_model.py", "detail.py"]
  .map((f) => readFileSync(path.join(PLAN_DIR, f), "utf8")).join("\n");

const designs = readdirSync(path.join(ROOT, "ontwerpen"))
  .filter((f) => f.endsWith(".json"))
  .map((f) => ({ id: path.basename(f, ".json"), ...JSON.parse(readFileSync(path.join(ROOT, "ontwerpen", f), "utf8")) }))
  .sort((a, b) => (a.order ?? 0) - (b.order ?? 0) || a.id.localeCompare(b.id));

mkdirSync(path.join(SITE, "designs"), { recursive: true });
const blender = findBlender();
const tmp = path.join(tmpdir(), "huis-site-build");
mkdirSync(tmp, { recursive: true });
const built = [];

for (const d of designs) {
  if (!/^[a-z0-9-]+$/.test(d.id)) throw new Error(`ontwerp-id "${d.id}": alleen a-z, 0-9 en -`);
  const out = path.join(SITE, "designs", d.id);
  mkdirSync(out, { recursive: true });
  const plan = merge(base, d.patch ?? {});
  delete plan._info; // working notes, not for the public site
  const planJson = JSON.stringify(plan, null, 2);
  const hash = createHash("sha256").update(planJson).update(scriptHash).digest("hex");
  const hashFile = path.join(out, "build.hash");
  const fresh = !force && existsSync(path.join(out, "model.glb")) && existsSync(hashFile) && readFileSync(hashFile, "utf8") === hash;

  writeFileSync(path.join(out, "design.json"), JSON.stringify({
    id: d.id, name: d.name, description: d.description ?? "",
    rooms: plan.rooms.filter((r) => !r.hideLabel && r.name).map(({ name, rect }) => ({ name, rect })),
  }, null, 2));
  execFileSync(process.execPath, [path.join(PLAN_DIR, "render-svg.mjs"), writePlan(d.id, planJson), path.join(out, "plattegrond.svg")]);

  if ((only.length && !only.includes(d.id)) || fresh) {
    console.log(`${d.id}: ongewijzigd, overgeslagen`);
  } else {
    console.log(`${d.id}: model bouwen…`);
    execFileSync(blender, ["-b", "--factory-startup", "--python", path.join(PLAN_DIR, "build_model.py")], {
      env: { ...process.env, HUIS_PLAN: path.join(tmp, `${d.id}.json`), HUIS_OUT: path.join(out, "model.glb") },
      stdio: ["ignore", "ignore", "inherit"],
    });
    if (!existsSync(path.join(out, "model.glb"))) throw new Error(`${d.id}: Blender schreef geen model`);
    writeFileSync(hashFile, hash);
    built.push(d.id);
  }
}

function writePlan(id, json) {
  const f = path.join(tmp, `${id}.json`);
  writeFileSync(f, json);
  return f;
}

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
const needThumb = designs.filter((d) => built.includes(d.id) || !existsSync(path.join(SITE, "designs", d.id, "thumb.png")));
if (needThumb.length && !edge) console.log("Edge niet gevonden: geen thumbnails");
if (needThumb.length && edge) {
  const server = await startServer(SITE);
  const { port } = server.address();
  for (const d of needThumb) {
    const shot = path.join(SITE, "designs", d.id, "thumb.png");
    // async: Edge fetches the page from the server running in this very process, so we must not block it
    await promisify(execFile)(edge, ["--headless", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--hide-scrollbars",
      `--user-data-dir=${path.join(tmp, "edge")}`, `--screenshot=${shot}`, "--window-size=960,640",
      "--virtual-time-budget=30000", `http://127.0.0.1:${port}/viewer.html?d=${d.id}&thumb`], { timeout: 180000 }).catch(() => {});
    console.log(`${d.id}: thumbnail ${existsSync(shot) ? "gemaakt" : "MISLUKT"}`);
  }
  server.close();
}
console.log(`Site klaar in ${SITE}  (bekijken: node serve.mjs)`);
