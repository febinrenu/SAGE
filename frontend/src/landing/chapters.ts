/** The landing page's chapters, in order. The rail, the mobile index and the scene all read this. */
export const CHAPTERS = [
  { id: "arrival", name: "Know" },
  { id: "problem", name: "Problem" },
  { id: "time", name: "Time" },
  { id: "conflict", name: "Conflict" },
  { id: "retrieval", name: "Retrieval" },
  { id: "decision", name: "Decision" },
  { id: "citations", name: "Citations" },
  { id: "try", name: "Try it" },
  { id: "measured", name: "Measured" },
  { id: "close", name: "Workspace" },
] as const;

export type ChapterId = (typeof CHAPTERS)[number]["id"];
