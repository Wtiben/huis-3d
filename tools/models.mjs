// Search and fetch ready-made 3D models (Sketchfab and BlenderKit) into assets/.
//
//   node tools/models.mjs search <query> [--source sf|bk|all] [--limit 8] [--max-faces 150000] [--thumbs <dir>]
//                                        [--paid]   (BlenderKit: also paid models; downloading those needs a plan)
//   node tools/models.mjs add <ref> <asset-id>      ref: "sf:<uid>", "bk:<id>", or a Sketchfab/BlenderKit URL
//   node tools/models.mjs list
//
// Results are numbered and carry a ref (sf:… / bk:…) to pass to `add`. `add` writes assets/models/<id>.glb and
// records where it came from in assets/models.json.
//
// Keys, set as user environment variables (never in the repo):
//   SKETCHFAB_TOKEN     Sketchfab > Settings > Password & API
//   BLENDERKIT_API_KEY  BlenderKit (blendkit.com) > Profile > Add-on > API key
import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const ASSETS = path.join(ROOT, "assets");
const REGISTRY = path.join(ASSETS, "models.json");
const SF = "https://api.sketchfab.com/v3";
const BK = "https://www.blendkit.com/api/v1";

// a shell started before the variable was set does not have it yet: on Windows read the user environment
function secret(name) {
  if (process.env[name]) return process.env[name];
  if (process.platform !== "win32") return undefined;
  try {
    return execFileSync("powershell.exe", ["-NoProfile", "-Command",
      `[Environment]::GetEnvironmentVariable("${name}","User")`], { encoding: "utf8" }).trim() || undefined;
  } catch { return undefined; }
}

const [cmd, ...rest] = process.argv.slice(2);
const VALUE_OPTS = new Set(["limit", "max-faces", "thumbs", "source"]);
const opt = (name, def) => { const i = rest.indexOf(`--${name}`); return i >= 0 ? rest[i + 1] : def; };
const positional = rest.filter((a, i) => !a.startsWith("--") && !(i > 0 && VALUE_OPTS.has(rest[i - 1].slice(2))));

async function getJson(url, headers = {}) {
  const r = await fetch(url, { headers });
  if (!r.ok) throw new Error(`${r.status} ${r.statusText} voor ${url.split("?")[0]}`);
  return r.json();
}
const registry = () => (existsSync(REGISTRY) ? JSON.parse(readFileSync(REGISTRY, "utf8")) : {});

// ------------------------------------------------------------------ Sketchfab
const sf = {
  async search(q, limit, maxFaces) {
    const p = new URLSearchParams({ type: "models", q, downloadable: "true", count: String(limit), max_face_count: String(maxFaces) });
    const res = await getJson(`${SF}/search?${p}`);
    return res.results.map((m) => {
      const imgs = (m.thumbnails?.images ?? []).slice().sort((a, b) => a.width - b.width);
      return { ref: `sf:${m.uid}`, name: m.name, author: m.user?.username, faces: m.faceCount, url: m.viewerUrl,
        license: m.license?.label, thumb: (imgs.find((i) => i.width >= 400) ?? imgs.at(-1))?.url };
    });
  },
  async add(uid) {
    const token = secret("SKETCHFAB_TOKEN");
    if (!token) throw new Error("SKETCHFAB_TOKEN ontbreekt");
    const m = await getJson(`${SF}/models/${uid}`);
    const dl = await getJson(`${SF}/models/${uid}/download`, { Authorization: `Token ${token}` });
    if (!dl.glb) throw new Error("dit model heeft geen .glb-download");
    return { glbUrl: dl.glb.url, info: { source: "sketchfab", name: m.name, ref: `sf:${uid}`, url: m.viewerUrl,
      author: m.user?.displayName || m.user?.username, license: m.license?.label, faces: m.faceCount } };
  },
};

// ------------------------------------------------------------------ BlenderKit
const bk = {
  async search(q, limit) {
    // only free models, unless --paid (needs a BlenderKit plan)
    const p = new URLSearchParams({ query: `${q} asset_type:model${rest.includes("--paid") ? "" : " is_free:true"}`, page_size: String(limit) });
    const res = await getJson(`${BK}/search/?${p}`);
    return res.results.filter((m) => m.files?.some((f) => f.fileType === "gltf")).map((m) => ({
      ref: `bk:${m.assetBaseId}`, name: m.name, author: m.author?.fullName || m.author?.firstName,
      faces: m.dictParameters?.faceCount, url: `https://www.blendkit.com/asset-gallery-detail/${m.assetBaseId}/`,
      license: `${m.isFree ? "gratis" : "betaald"}, ${m.license}`, thumb: m.thumbnailMiddleUrl,
    }));
  },
  async add(id) {
    const key = secret("BLENDERKIT_API_KEY");
    if (!key) throw new Error("BLENDERKIT_API_KEY ontbreekt");
    const m = (await getJson(`${BK}/search/?${new URLSearchParams({ query: `asset_base_id:${id}` })}`)).results[0];
    if (!m) throw new Error(`BlenderKit-model ${id} niet gevonden`);
    const file = m?.files?.find((f) => f.fileType === "gltf");
    if (!file) throw new Error("dit model heeft geen glTF-download op BlenderKit");
    const dl = await getJson(`${file.downloadUrl}?scene_uuid=${randomUUID()}`, { Authorization: `Bearer ${key}` });
    return { glbUrl: dl.filePath, info: { source: "blenderkit", name: m.name, ref: `bk:${m.assetBaseId}`,
      url: `https://www.blendkit.com/asset-gallery-detail/${m.assetBaseId}/`, author: m.author?.fullName,
      license: m.license, faces: m.dictParameters?.faceCount } };
  },
};

// ------------------------------------------------------------------ commands
async function search() {
  const q = positional.join(" ");
  if (!q) throw new Error("zoekterm ontbreekt");
  const source = opt("source", "all"), limit = Number(opt("limit", "8")), maxFaces = Number(opt("max-faces", "150000"));
  const lists = await Promise.all([
    source === "bk" ? [] : sf.search(q, limit, maxFaces).catch((e) => (console.error(`Sketchfab: ${e.message}`), [])),
    source === "sf" ? [] : bk.search(q, limit).catch((e) => (console.error(`BlenderKit: ${e.message}`), [])),
  ]);
  const dir = opt("thumbs");
  if (dir) mkdirSync(dir, { recursive: true });
  let n = 0;
  for (const [label, list] of [["Sketchfab", lists[0]], ["BlenderKit", lists[1]]]) {
    if (!list.length) continue;
    console.log(`== ${label}`);
    for (const m of list) {
      const nr = String(++n).padStart(2, "0");
      console.log(`${nr}. ${m.name}  [${m.ref}]`);
      console.log(`    ${m.faces ? `${Number(m.faces).toLocaleString("nl-NL")} vlakken · ` : ""}door ${m.author ?? "?"} · ${m.license ?? "?"}`);
      console.log(`    ${m.url}`);
      if (dir && m.thumb) {
        const f = path.join(dir, `${nr}-${m.ref.replace(":", "-")}.jpg`);
        try { writeFileSync(f, Buffer.from(await (await fetch(m.thumb)).arrayBuffer())); console.log(`    preview: ${f}`); } catch { /* skip */ }
      }
    }
  }
  if (!n) console.log("Niets gevonden.");
}

function parseRef(s) {
  if (/^sf:/.test(s)) return ["sf", s.slice(3)];
  if (/^bk:/.test(s)) return ["bk", s.slice(3)];
  if (/sketchfab\.com/.test(s)) return ["sf", s.match(/([0-9a-f]{32})/)[1]];
  if (/blen(der)?kit\.com/.test(s)) return ["bk", s.match(/([0-9a-f-]{36})/)[1]];
  if (/^[0-9a-f]{32}$/.test(s)) return ["sf", s];
  throw new Error(`onbekende ref "${s}" (gebruik sf:<uid> of bk:<id>)`);
}

async function add() {
  const [ref, id] = positional;
  if (!ref || !id) throw new Error("gebruik: add <ref> <asset-id>");
  if (!/^[a-z0-9-]+$/.test(id)) throw new Error("asset-id: alleen a-z, 0-9 en -");
  const [src, key] = parseRef(ref);
  const { glbUrl, info } = await (src === "sf" ? sf : bk).add(key);
  mkdirSync(path.join(ASSETS, "models"), { recursive: true });
  const file = path.join(ASSETS, "models", `${id}.glb`);
  const r = await fetch(glbUrl);
  if (!r.ok) throw new Error(`download mislukt: ${r.status}`);
  writeFileSync(file, Buffer.from(await r.arrayBuffer()));
  const reg = registry();
  reg[id] = { ...info, added: new Date().toISOString().slice(0, 10) };
  writeFileSync(REGISTRY, JSON.stringify(reg, null, 2) + "\n");
  console.log(`${id}: ${info.name} (${info.source}), ${(statSync(file).size / 1e6).toFixed(1)} MB -> assets/models/${id}.glb`);
}

function list() {
  const reg = registry();
  for (const [id, r] of Object.entries(reg)) console.log(`${id}: ${r.name} · ${r.source ?? "sketchfab"} · ${r.url}`);
  if (!Object.keys(reg).length) console.log("Nog geen modellen.");
}

const cmds = { search, add, list };
if (!cmds[cmd]) {
  console.log("gebruik: node tools/models.mjs search|add|list …");
  process.exit(1);
}
try { await cmds[cmd](); } catch (e) { console.error(`Fout: ${e.message}`); process.exit(1); }
