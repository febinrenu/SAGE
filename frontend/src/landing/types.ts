/** The landing page's real numbers (null when the API could not be reached). */
export interface LandingData {
  documents: number | null;
  passages: number | null;
  claims: number | null;
  changeEvents: number | null;
  conflictsResolved: number | null;
  conflictsOpen: number | null;
  quarantined: number | null;
  years: number[];
  topics: string[];
  evaluation: {
    runId: string;
    questions: number | null;
    runs: number | null;
    models: string[];
    statusAccuracy: number | null;
    answerCorrectness: number | null;
    overRefusal: number | null;
    consistency: number | null;
    failures: number | null;
    internalLeaks: number | null;
  } | null;
  example: {
    question: string;
    answer: string;
    segments: { text: string; citation_indices: number[] }[] | null;
    citations: { title: string; passage: string; passage_id: string; doc_type: string; date: string | null }[];
  } | null;
}
