import "server-only";

import { readFile } from "node:fs/promises";
import path from "node:path";

import { replayFetch, type DemoAsk, type SnapshotStore } from "./replay";

/**
 * Recorded API responses on disk, written by `scripts/record-demo.mjs`:
 * `index.json` maps each recorded GET key to a file under `get/`, and `asks.json` holds the
 * recorded questions. Files are read on first use and kept in memory.
 */
interface Index {
  recorded_at: string;
  get: Record<string, string>;
}

export function fileStore(dir: string): SnapshotStore {
  const root = path.resolve(process.cwd(), dir);
  let index: Promise<Index> | undefined;
  let asks: Promise<Record<string, DemoAsk>> | undefined;
  const cache = new Map<string, Promise<unknown>>();
  const load = async (file: string) => JSON.parse(await readFile(path.join(root, file), "utf-8")) as unknown;
  return {
    async get(key) {
      index ??= load("index.json") as Promise<Index>;
      const file = (await index).get[key];
      if (!file) return undefined;
      if (!cache.has(file)) cache.set(file, load(path.join("get", file)));
      return cache.get(file);
    },
    asks() {
      asks ??= load("asks.json") as Promise<Record<string, DemoAsk>>;
      return asks;
    },
  };
}

let replay: typeof fetch | undefined;

/** The replaying fetch for a snapshot directory, built once per server process. */
export function demoFetch(dir: string): typeof fetch {
  replay ??= replayFetch(fileStore(dir));
  return replay;
}
