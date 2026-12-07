// Zet huis.glb (base64) en de ruimtes uit plattegrond.json in viewer.template.html -> huis.html.
// Gebruik: node make-viewer.mjs   (na het bouwen van huis.glb met build_model.py)
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const dir = path.dirname(fileURLToPath(import.meta.url));
const glb = readFileSync(path.join(dir, "huis.glb")).toString("base64");
const plan = JSON.parse(readFileSync(path.join(dir, "plattegrond.json"), "utf8"));
const rooms = plan.rooms.filter((r) => !r.hideLabel && r.name).map(({ name, rect }) => ({ name, rect }));
const html = readFileSync(path.join(dir, "viewer.template.html"), "utf8")
  .replace("__GLB__", () => glb)
  .replace("__ROOMS__", () => JSON.stringify(rooms));
writeFileSync(path.join(dir, "huis.html"), html);
console.log(`huis.html geschreven (${Math.round(html.length / 1024)} kB)`);
