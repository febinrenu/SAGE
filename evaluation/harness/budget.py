"""Plan the cost of an evaluation before running it, and refuse to overspend a free tier."""

from __future__ import annotations

import math
from dataclasses import dataclass

# Conservative daily token allowances for the free tiers in config/providers.yaml.
# These are planning figures, not guarantees: check the provider's current limits.
DEFAULT_DAILY_TOKENS: dict[str, float] = {
    "extractive": math.inf,
    "local": math.inf,
    # Four keys x about 200k tokens/day. The daily figure is not confirmed by the API.
    "groq": 800_000,
    "hosted-primary": 1_000_000,
}


@dataclass(frozen=True)
class BudgetPlan:
    questions: int
    runs: int
    calls_per_question: float
    tokens_per_call: int
    budget_tokens: float

    @property
    def total_calls(self) -> int:
        return math.ceil(self.questions * self.runs * self.calls_per_question)

    @property
    def total_tokens(self) -> int:
        return self.total_calls * self.tokens_per_call

    @property
    def within_budget(self) -> bool:
        return self.total_tokens <= self.budget_tokens

    def describe(self) -> str:
        budget = "unlimited" if math.isinf(self.budget_tokens) else f"{int(self.budget_tokens):,}"
        return (
            f"{self.questions} questions x {self.runs} runs x {self.calls_per_question:g} calls "
            f"= {self.total_calls} calls, about {self.total_tokens:,} tokens (budget {budget})"
        )


def plan(
    questions: int,
    runs: int,
    profile: str,
    *,
    calls_per_question: float = 2.0,
    tokens_per_call: int = 3500,
    token_budget: float | None = None,
) -> BudgetPlan:
    budget = (
        token_budget if token_budget is not None else DEFAULT_DAILY_TOKENS.get(profile, 200_000)
    )
    return BudgetPlan(questions, runs, calls_per_question, tokens_per_call, budget)
