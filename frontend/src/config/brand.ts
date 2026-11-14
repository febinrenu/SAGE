/**
 * The product's name and description. Nothing else in the frontend spells the name out:
 * a test fails if it appears anywhere else in src/.
 */
export const brand = {
  name: "Sage",
  tagline: "Know what you don't know.",
  description:
    "An evidence-grounded support agent: it answers from the documentation, cites the exact passage, discloses disagreements and declines when the evidence does not hold.",
  corpusNotice: "The knowledge base belongs to Paperkite, a fictional company; it is test data.",
} as const;
