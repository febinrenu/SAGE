import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { StatusBadge } from "@/components/ui/badges";
import { Markdown } from "@/components/ui/markdown";
import { TooltipProvider } from "@/components/ui/overlay";
import { ErrorState, UnavailableMetric } from "@/components/ui/states";
import { betaDensity } from "@/components/viz/beta-curve";
import { betaSummary } from "@/components/viz/reliability";
import { ApiError } from "@/lib/api/errors";

describe("Markdown", () => {
  it("never renders raw HTML or script links from the API", () => {
    const { container } = render(
      <Markdown>{'# Report\n\n<script>alert(1)</script><img src=x onerror="alert(1)">\n\n[click](javascript:alert(1))'}</Markdown>,
    );
    expect(screen.getByRole("heading", { name: "Report" })).toBeInTheDocument();
    expect(container.querySelector("script")).toBeNull();
    expect(container.querySelector("img")).toBeNull();
    const link = container.querySelector("a");
    expect(link?.getAttribute("href") ?? "").not.toMatch(/javascript:/i);
  });

  it("renders tables from GitHub-flavoured Markdown", () => {
    render(<Markdown>{"| metric | value |\n| --- | --- |\n| status | 95% |"}</Markdown>);
    expect(screen.getByRole("table")).toBeInTheDocument();
  });
});

describe("states", () => {
  it("shows the error code and request id of an API failure", () => {
    const retry = vi.fn();
    render(
      <TooltipProvider>
        <ErrorState error={new ApiError(500, "internal_error", "Boom", "req-42")} onRetry={retry} />
      </TooltipProvider>,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Something went wrong");
    expect(screen.getByText("internal_error")).toBeInTheDocument();
    expect(screen.getByText("req-42")).toBeInTheDocument();
  });

  it("explains a service that is not ready instead of crashing", async () => {
    const retry = vi.fn();
    render(<ErrorState error={new ApiError(503, "not_ready", "Not ready", null, { reasons: ["facts not loaded"] })} onRetry={retry} />);
    expect(screen.getByRole("status")).toHaveTextContent("The knowledge base is not ready yet");
    expect(screen.getByText("facts not loaded")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Check again/ }));
    expect(retry).toHaveBeenCalled();
  });

  it("says a page is unavailable without revealing whether it exists", () => {
    render(<ErrorState error={new ApiError(404, "not_found", "Missing", null)} />);
    expect(screen.getByText("It does not exist, or it is not published for customers.")).toBeInTheDocument();
  });

  it("describes an unreachable service", () => {
    render(<ErrorState error={new ApiError(0, "offline", "x", null)} />);
    expect(screen.getByText("The service can't be reached")).toBeInTheDocument();
  });

  it("marks a missing metric rather than estimating it", () => {
    render(<UnavailableMetric />);
    expect(screen.getByText("Not measured")).toBeInTheDocument();
  });

  it("labels every outcome in words, not colour alone", () => {
    render(
      <>
        {["answered", "clarify", "abstained", "refused"].map((s) => (
          <StatusBadge key={s} status={s} />
        ))}
      </>,
    );
    for (const label of ["Answered", "Needs one detail", "Not in the documentation", "Declined"]) {
      expect(screen.getByText(label)).toBeInTheDocument();
    }
  });
});

describe("reliability maths", () => {
  it("integrates the Beta density to one", () => {
    const steps = 2000;
    let total = 0;
    for (let i = 0; i < steps; i++) total += betaDensity((i + 0.5) / steps, 3, 5) / steps;
    expect(total).toBeCloseTo(1, 2);
    expect(betaDensity(0, 2, 2)).toBe(0);
  });

  it("narrows the band as evidence grows", () => {
    const few = betaSummary(2, 2);
    const many = betaSummary(200, 200);
    expect(few.mean).toBeCloseTo(0.5);
    expect(many.high - many.low).toBeLessThan(few.high - few.low);
    expect(few.low).toBeGreaterThanOrEqual(0);
  });
});
