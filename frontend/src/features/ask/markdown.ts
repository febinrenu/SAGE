import type { ValidatedAskResponse } from "@/lib/api/ask-schema";

/** The answer as Markdown, with numbered citations to the exact passages. */
export function answerAsMarkdown(question: string, response: ValidatedAskResponse): string {
  const lines: string[] = [`**Q:** ${question}`, ""];
  if (response.answer_segments?.length) {
    lines.push(
      response.answer_segments
        .map((s) => `${s.text}${s.citation_indices.map((i) => `[${i + 1}]`).join("")}`)
        .join(" "),
    );
  } else if (response.answer) {
    lines.push(response.answer);
  }
  if (response.citations.length) {
    lines.push("", "Sources:");
    response.citations.forEach((c, i) => {
      lines.push(`${i + 1}. ${c.title} (${c.passage_id}): "${c.passage}"`);
    });
  }
  if (response.conflicts.length) {
    lines.push("", "Disagreements in the documentation:");
    for (const conflict of response.conflicts) {
      lines.push(`- ${conflict.resolution}`);
    }
  }
  lines.push("", `_${response.status}, ${response.model}, ${response.latency_ms} ms_`);
  return lines.join("\n");
}
