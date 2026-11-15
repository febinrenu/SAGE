// Checks gzip JavaScript budgets against the last production build in .next/.
//   - initial JS of the landing page (the lazily loaded 3D scene excluded): 180 KB
//   - the lazily loaded 3D scene: 350 KB
//   - initial JS of every application route: 350 KB (the workspace shares one data layer)
// Run `pnpm build` first. Exits non-zero when a budget is exceeded.
import { readFileSync, readdirSync, statSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join, relative, sep } from "node:path";
import { gzipSync } from "node:zlib";
import vm from "node:vm";

const KB = 1024;
const BUDGETS = { landing: 180 * KB, scene: 350 * KB, route: 350 * KB };
const root = fileURLToPath(new URL("..", import.meta.url));
const next = join(root, process.env.NEXT_DIST_DIR || ".next");

if (!existsSync(join(next, "build-manifest.json"))) {
  console.error("No production build found. Run `pnpm build` first.");
  process.exit(2);
}

const gzCache = new Map();
function gz(file) {
  if (!gzCache.has(file)) {
    gzCache.set(file, gzipSync(readFileSync(join(next, file))).length);
  }
  return gzCache.get(file);
}
const sum = (files) => [...files].reduce((total, f) => total + gz(f), 0);
const fmt = (bytes) => `${(bytes / KB).toFixed(1)} KB`;

const buildManifest = JSON.parse(readFileSync(join(next, "build-manifest.json"), "utf8"));
const rootFiles = buildManifest.rootMainFiles ?? [];

function walk(dir) {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? walk(path) : [path];
  });
}

const routes = new Map();
for (const file of walk(join(next, "server", "app"))) {
  if (!file.endsWith("page_client-reference-manifest.js")) continue;
  const sandbox = { self: {}, globalThis: {} };
  sandbox.globalThis = sandbox.self;
  vm.runInNewContext(readFileSync(file, "utf8"), sandbox);
  const manifest = sandbox.self.__RSC_MANIFEST ?? {};
  for (const [route, entry] of Object.entries(manifest)) {
    const files = new Set(rootFiles);
    for (const list of Object.values(entry.entryJSFiles ?? {})) list.forEach((f) => files.add(f));
    routes.set(route.replace(/\/page$/, "") || "/", files);
  }
}

const initial = new Set([...routes.values()].flatMap((files) => [...files]));
const chunkDir = join(next, "static", "chunks");
const lazy3d = walk(chunkDir)
  .map((path) => relative(next, path).split(sep).join("/"))
  .filter((file) => file.endsWith(".js") && !initial.has(file))
  .filter((file) => readFileSync(join(next, file), "utf8").includes("WebGLRenderer"));

const failures = [];
const rows = [];
for (const [route, files] of [...routes.entries()].sort()) {
  if (route.startsWith("/_")) continue;
  const isLanding = route === "/(marketing)";
  const limit = isLanding ? BUDGETS.landing : BUDGETS.route;
  const size = sum(files);
  rows.push([route, size, limit]);
  if (size > limit) failures.push(`${route}: ${fmt(size)} > ${fmt(limit)}`);
}
const sceneSize = sum(lazy3d);
rows.push(["3D scene (lazy)", sceneSize, BUDGETS.scene]);
if (lazy3d.length === 0) failures.push("3D scene chunk not found: is it still loaded lazily?");
if (sceneSize > BUDGETS.scene) failures.push(`3D scene: ${fmt(sceneSize)} > ${fmt(BUDGETS.scene)}`);

const width = Math.max(...rows.map(([name]) => name.length));
for (const [name, size, limit] of rows) {
  console.log(`${name.padEnd(width)}  ${fmt(size).padStart(9)}  / ${fmt(limit)}`);
}
if (failures.length) {
  console.error(`\nOver budget:\n  ${failures.join("\n  ")}`);
  process.exit(1);
}
console.log("\nAll bundles are within budget.");
