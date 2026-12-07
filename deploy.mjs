// Publishes site/ to the gh-pages branch of this repo's "origin" (GitHub Pages serves that branch).
// Usage: node deploy.mjs [--no-build]
//
// The branch is rebuilt from scratch on every deploy (one commit, force-pushed), so the binary models never pile
// up in the git history.
import { execFileSync } from "node:child_process";
import { cpSync, existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const SITE = path.join(ROOT, "site");
const git = (cwd, ...a) => execFileSync("git", a, { cwd, encoding: "utf8", stdio: ["ignore", "pipe", "inherit"] }).trim();

if (!process.argv.includes("--no-build")) {
  execFileSync(process.execPath, [path.join(ROOT, "build-site.mjs")], { stdio: "inherit" });
}
if (!existsSync(path.join(SITE, "index.html"))) throw new Error("site/ is leeg; eerst node build-site.mjs");

const origin = git(ROOT, "remote", "get-url", "origin");
const source = git(ROOT, "rev-parse", "--short", "HEAD");
const dir = mkdtempSync(path.join(tmpdir(), "huis-deploy-"));
try {
  cpSync(SITE, dir, { recursive: true, filter: (f) => path.basename(f) !== "build.hash" });
  git(dir, "init", "-q", "-b", "gh-pages");
  git(dir, "add", "-A");
  git(dir, "-c", "user.name=deploy", "-c", "user.email=deploy@localhost", "commit", "-q", "-m", `Site from ${source}`);
  // use the same credential helpers as this repo (it pins the GitHub account that owns the site)
  let helpers = [];
  try { helpers = git(ROOT, "config", "--local", "--get-all", "credential.helper").split(/\r?\n/); } catch { /* none set */ }
  git(dir, ...helpers.flatMap((h) => ["-c", `credential.helper=${h}`]), "push", "-q", "--force", origin, "gh-pages");
  console.log(`Gepubliceerd naar gh-pages van ${origin}`);
} finally {
  rmSync(dir, { recursive: true, force: true });
}
