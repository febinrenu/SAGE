// Exit 0 when the production build in .next is current, 1 when it is missing or older than any
// source file. Used by start.bat to skip rebuilding an up-to-date app.
import { existsSync, readdirSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

const root = fileURLToPath(new URL("..", import.meta.url));
const buildId = join(root, ".next", "BUILD_ID");

if (!existsSync(buildId)) process.exit(1);
const built = statSync(buildId).mtimeMs;

function newer(path) {
  const info = statSync(path);
  if (!info.isDirectory()) return info.mtimeMs > built;
  return readdirSync(path).some((name) => newer(join(path, name)));
}

const inputs = ["src", "public", "package.json", "pnpm-lock.yaml", "next.config.ts", "tsconfig.json"]
  .map((name) => join(root, name))
  .filter((path) => existsSync(path));

process.exit(inputs.some(newer) ? 1 : 0);
