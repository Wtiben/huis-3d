// Local dev server with live reload: node dev.mjs [port] [--tailscale]  ->  http://localhost:5173
//   --tailscale  also listen on this PC's Tailscale address, so a phone in the tailnet can open it
//
// Watches the sources and rebuilds only what is needed, then reloads the open pages:
//   web/, plattegrond/viewer.template.html          -> pages only (under a second)
//   ontwerpen/<id>.json                               -> that design's furnishing (and designs building on it)
//   plattegrond/plattegrond.json, *.py                -> the house (shared) and, for script changes, the furnishings
// Thumbnails are skipped here; build-site.mjs / deploy.mjs make them.
import { execFileSync, spawn } from "node:child_process";
import { mkdirSync, watch } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { startServer } from "./static-server.mjs";

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const port = Number(process.argv.slice(2).find((a) => /^\d+$/.test(a)) ?? 5173);
const tailscale = process.argv.includes("--tailscale");
const clients = new Set();

function send(event) {
  const data = `data: ${JSON.stringify(event)}\n\n`;
  for (const res of clients) res.write(data);
}

// Live-reload client: a small status pill, reload when a build is done.
const inject = `<script>
window.__HUIS_DEV = true;
(() => {
  const pill = Object.assign(document.createElement("div"), { style:
    "position:fixed;right:12px;bottom:12px;z-index:9999;padding:6px 12px;border-radius:8px;font:13px system-ui;" +
    "background:#222;color:#fff;box-shadow:0 2px 10px rgba(0,0,0,.3);display:none" });
  document.body.append(pill);
  const show = (t, bg) => { pill.textContent = t; pill.style.background = bg; pill.style.display = "block"; };
  const es = new EventSource("/__dev");
  es.onmessage = (m) => {
    const e = JSON.parse(m.data);
    if (e.type === "building") show(e.msg, "#2f6fd6");
    if (e.type === "error") show(e.msg, "#b3261e");
    if (e.type === "reload") location.reload();
  };
})();
</script>`;

const handle = (req, res) => {
  if (req.url !== "/__dev") return false;
  res.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-cache", connection: "keep-alive" });
  res.write(": ok\n\n");
  clients.add(res);
  req.on("close", () => clients.delete(res));
  return true;
};

// ---------------------------------------------------------------- build queue
let running = false;
let pending = null; // { pages: bool, designs: Set | "all" }

function queue(job) {
  if (!pending) pending = { pages: false, designs: new Set() };
  pending.pages ||= job.pages;
  if (job.designs === "all" || pending.designs === "all") pending.designs = "all";
  else for (const d of job.designs ?? []) pending.designs.add(d);
  if (!running) setTimeout(run, 250); // debounce bursts of file events (editors save in steps)
}

async function run() {
  if (running || !pending) return;
  running = true;
  const job = pending;
  pending = null;
  const models = job.designs === "all" || job.designs.size > 0;
  const args = models
    ? ["--no-thumbs", ...(job.designs === "all" ? [] : [...job.designs])]
    : ["--pages-only"];
  const label = !models ? "pagina's" : job.designs === "all" ? "alle ontwerpen" : [...job.designs].join(", ");
  if (models) send({ type: "building", msg: `Model wordt gebouwd (${label})…` });
  const started = Date.now();
  const code = await new Promise((resolve) => {
    const p = spawn(process.execPath, [path.join(ROOT, "build-site.mjs"), ...args], { stdio: ["ignore", "inherit", "pipe"] });
    let err = "";
    p.stderr.on("data", (b) => { err += b; process.stderr.write(b); });
    p.on("close", (c) => { if (c) send({ type: "error", msg: `Bouwen mislukt: ${err.trim().split("\n").at(-1) ?? c}` }); resolve(c); });
  });
  console.log(`[dev] ${label} ${code ? "MISLUKT" : "klaar"} in ${((Date.now() - started) / 1000).toFixed(1)} s`);
  if (!code) send({ type: "reload" });
  running = false;
  if (pending) run();
}

// ---------------------------------------------------------------- watchers
function onChange(dir, file) {
  if (!file) return;
  const f = file.replaceAll("\\", "/");
  if (dir === "web" || f === "viewer.template.html") return queue({ pages: true });
  // a design can build on another ("extends"): rebuild them all, unchanged ones are skipped by their hash
  if (dir === "ontwerpen" && f.endsWith(".json")) return queue({ pages: true, designs: "all" });
  if (dir === "plattegrond" && (f === "plattegrond.json" || f.endsWith(".py"))) return queue({ pages: true, designs: "all" });
  if (dir === "assets" && (f.endsWith(".glb") || f === "models.json")) return queue({ pages: true, designs: "all" });
}
for (const dir of ["web", "ontwerpen", "plattegrond", "assets"]) {
  mkdirSync(path.join(ROOT, dir), { recursive: true });
  watch(path.join(ROOT, dir), { recursive: true }, (_ev, file) => onChange(dir, file));
}

// first build: pages always, models only where they are missing or out of date (build-site skips the rest)
queue({ pages: true, designs: "all" });
await startServer(path.join(ROOT, "site"), port, { inject, handle });
console.log(`Dev-server op http://localhost:${port}  (live reload; Ctrl+C om te stoppen)`);
if (tailscale) {
  try {
    const ip = execFileSync("tailscale", ["ip", "-4"], { encoding: "utf8" }).trim().split(/\s+/)[0];
    await startServer(path.join(ROOT, "site"), port, { inject, handle, host: ip });
    const name = JSON.parse(execFileSync("tailscale", ["status", "--json"], { encoding: "utf8" })).Self?.DNSName?.replace(/\.$/, "");
    console.log(`Ook via Tailscale: http://${ip}:${port}${name ? `  of  http://${name}:${port}` : ""}`);
  } catch (e) {
    console.log(`Tailscale-adres niet beschikbaar: ${String(e.message).split(/\r?\n/)[0]}`);
  }
}
