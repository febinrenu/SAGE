// Fails when src/lib/api/schema.d.ts is out of date with src/lib/api/openapi.json.
// openapi.json itself is generated from the Django API (`make web-schema`); CI regenerates
// it and checks `git diff` separately, so together the two checks catch any drift.
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

const root = fileURLToPath(new URL("..", import.meta.url));
const committed = join(root, "src", "lib", "api", "schema.d.ts");
const dir = mkdtempSync(join(tmpdir(), "api-types-"));
const fresh = join(dir, "schema.d.ts");

try {
  execFileSync(
    process.execPath,
    [
      join(root, "node_modules", "openapi-typescript", "bin", "cli.js"),
      join(root, "src", "lib", "api", "openapi.json"),
      "-o",
      fresh,
    ],
    { stdio: "pipe" },
  );
  const normalise = (text) => text.replace(/\r\n/g, "\n").trimEnd();
  if (normalise(readFileSync(fresh, "utf8")) !== normalise(readFileSync(committed, "utf8"))) {
    console.error("src/lib/api/schema.d.ts is stale. Run `pnpm gen:api` and commit the result.");
    process.exit(1);
  }
  console.log("API types match openapi.json.");
} finally {
  rmSync(dir, { recursive: true, force: true });
}
