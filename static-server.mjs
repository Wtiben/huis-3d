// Tiny static file server for site/ (used by serve.mjs and by build-site.mjs for thumbnails).
import { createServer } from "node:http";
import { createReadStream, readFileSync, statSync } from "node:fs";
import path from "node:path";

const TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
  ".glb": "model/gltf-binary", ".png": "image/png", ".jpg": "image/jpeg", ".svg": "image/svg+xml", ".css": "text/css",
};

// options.handle(req, res) -> true when it answered the request itself;
// options.host: address to listen on (default 127.0.0.1, this PC only).
// options.inject: snippet added before </body> of every HTML page (dev live reload).
export function startServer(root, port = 0, options = {}) {
  const server = createServer((req, res) => {
    if (options.handle?.(req, res)) return;
    let p = decodeURIComponent(new URL(req.url, "http://x").pathname);
    if (p.endsWith("/")) p += "index.html";
    const file = path.resolve(root, "." + path.posix.normalize(p));
    if (!file.startsWith(path.resolve(root))) { res.writeHead(403).end(); return; }
    try {
      if (!statSync(file).isFile()) throw new Error();
      const type = TYPES[path.extname(file)] ?? "application/octet-stream";
      res.writeHead(200, { "content-type": type, "cache-control": "no-cache" });
      if (options.inject && type.startsWith("text/html")) {
        res.end(readFileSync(file, "utf8").replace("</body>", `${options.inject}</body>`));
      } else {
        createReadStream(file).pipe(res);
      }
    } catch { res.writeHead(404).end("niet gevonden"); }
  });
  return new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(port, options.host ?? "127.0.0.1", () => resolve(server));
  });
}
