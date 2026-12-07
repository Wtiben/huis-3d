// Serve the built site locally: node serve.mjs [port]  ->  http://localhost:8080
import path from "node:path";
import { fileURLToPath } from "node:url";
import { startServer } from "./static-server.mjs";

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), "site");
const port = Number(process.argv[2] ?? 8080);
await startServer(root, port);
console.log(`Site op http://localhost:${port}  (Ctrl+C om te stoppen)`);
