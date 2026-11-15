#!/usr/bin/env node
/**
 * Records a running Sage API into a directory the web app can replay (the static demo).
 *
 *   node scripts/record-demo.mjs --api http://127.0.0.1:8000 --out demo-snapshot [--questions file.json]
 *
 * Every read route the web app uses is recorded whole (every document, fact and evaluation run).
 * Questions come from the API's own examples plus an optional JSON list of strings; a clarifying
 * answer is recorded with each option it offers, each asked in a fresh conversation. Nothing is
 * edited: the files hold exactly what the API returned.
 */
import { createHash } from "node:crypto";
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import path from "node:path";

const args = Object.fromEntries(
  process.argv.slice(2).reduce((pairs, value, i, all) => (value.startsWith("--") ? [...pairs, [value.slice(2), all[i + 1]]] : pairs), []),
);
const API = (args.api ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
const OUT = path.resolve(args.out ?? "demo-snapshot");
const KEY = process.env.SAGE_API_KEY;
const headers = { accept: "application/json", ...(KEY ? { authorization: `Bearer ${KEY}` } : {}) };

const questionKey = (text) => text.toLowerCase().replace(/\s+/g, " ").trim().replace(/[\s.?!]+$/, "");
const getKey = (pathname, params = {}) => {
  const query = new URLSearchParams(Object.entries(params).sort(([a], [b]) => a.localeCompare(b))).toString();
  return query ? `${pathname}?${query}` : pathname;
};

const index = { recorded_at: new Date().toISOString(), api: "recorded from a local Sage API", get: {} };

/** fetch, waiting out the API's throttle (429 with Retry-After) instead of failing. */
async function polite(url, init) {
  for (let attempt = 0; ; attempt += 1) {
    const response = await fetch(url, init);
    if (response.status !== 429 || attempt >= 20) return response;
    const wait = Number(response.headers.get("retry-after")) || 5;
    await new Promise((resolve) => setTimeout(resolve, wait * 1000));
  }
}

async function call(pathname, params = {}) {
  const url = `${API}${pathname}${Object.keys(params).length ? `?${new URLSearchParams(params)}` : ""}`;
  const response = await polite(url, { headers });
  if (!response.ok) throw new Error(`${response.status} for ${url}`);
  return response.json();
}

async function record(pathname, params = {}, body = undefined) {
  const data = body ?? (await call(pathname, params));
  const key = getKey(pathname, params);
  const file = `${createHash("sha1").update(key).digest("hex").slice(0, 16)}.json`;
  await writeFile(path.join(OUT, "get", file), JSON.stringify(data));
  index.get[key] = file;
  return data;
}

async function ask(question, conversationId) {
  const response = await polite(`${API}/api/v1/ask`, {
    method: "POST",
    headers: { ...headers, "content-type": "application/json" },
    body: JSON.stringify(conversationId ? { question, conversation_id: conversationId } : { question }),
  });
  if (!response.ok) throw new Error(`ask failed (${response.status}) for: ${question}`);
  return response.json();
}

async function main() {
  await rm(OUT, { recursive: true, force: true });
  await mkdir(path.join(OUT, "get"), { recursive: true });

  for (const route of ["ready", "health", "overview", "source-quality", "facts", "conflicts", "changes", "reliability", "examples", "models", "models/status"]) {
    await record(`/api/v1/${route}`);
  }
  for (const status of ["resolved", "unresolved"]) await record("/api/v1/conflicts", { status });
  for (const days of [1, 7, 14, 30]) await record("/api/v1/activity", { days: String(days) });

  const documents = await record("/api/v1/documents");
  for (const doc of documents.results) await record(`/api/v1/documents/${encodeURIComponent(doc.doc_id)}`);
  const facts = await call("/api/v1/facts");
  for (const fact of facts.results) await record(`/api/v1/facts/${encodeURIComponent(fact.fact_key)}`);

  const runs = await record("/api/v1/evaluations");
  for (const run of runs.results) {
    const base = `/api/v1/evaluations/${encodeURIComponent(run.run_id)}`;
    await record(base);
    for (const extra of ["report", "calibration", "retrieval"]) await record(`${base}/${extra}`);
    const rows = [];
    for (let page = 1; ; page += 1) {
      const chunk = await call(`${base}/responses`, { page: String(page), page_size: "200" });
      rows.push(...chunk.results);
      if (rows.length >= chunk.count || chunk.results.length === 0) break;
    }
    await record(`${base}/responses`, {}, { run_id: run.run_id, count: rows.length, results: rows });
  }

  const examples = (await call("/api/v1/examples")).results.map((e) => e.question);
  const extra = args.questions ? JSON.parse(await readFile(args.questions, "utf-8")) : [];
  const questions = [...new Set([...examples, ...extra.map((q) => (typeof q === "string" ? q : q.question))])];
  const asks = {};
  for (const question of questions) {
    const first = await ask(question);
    const entry = { response: first };
    await record(`/api/v1/conversations/${first.conversation_id}`);
    const options = first.status === "clarify" ? first.clarification?.options ?? [] : [];
    if (options.length) {
      entry.branches = {};
      for (const option of options) {
        const fresh = await ask(question);
        entry.branches[questionKey(option)] = await ask(option, fresh.conversation_id);
      }
    }
    asks[questionKey(question)] = entry;
    console.log(`${first.status.padEnd(9)} ${question}${options.length ? ` (+${options.length} options)` : ""}`);
  }
  await writeFile(path.join(OUT, "asks.json"), JSON.stringify(asks));
  await writeFile(path.join(OUT, "index.json"), JSON.stringify(index));
  console.log(`Recorded ${Object.keys(index.get).length} routes and ${questions.length} questions into ${OUT}`);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
