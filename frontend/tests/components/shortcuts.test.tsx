import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { JUMPS, Shortcuts } from "@/components/shell/shortcuts";
import { CopyButton } from "@/components/ui/copy-button";
import { toast, Toaster } from "@/components/ui/toast";

import { router } from "../support/setup";

beforeEach(() => {
  router.push.mockClear();
});

describe("keyboard shortcuts", () => {
  it("opens the reference with ?", async () => {
    render(<Shortcuts />);
    await userEvent.keyboard("?");
    expect(screen.getByRole("dialog", { name: "Keyboard shortcuts" })).toBeInTheDocument();
    for (const jump of JUMPS) expect(screen.getByText(`Go to ${jump.label}`)).toBeInTheDocument();
  });

  it("jumps with g and a letter, and n starts a new question", async () => {
    render(<Shortcuts />);
    await userEvent.keyboard("ge");
    expect(router.push).toHaveBeenCalledWith("/app/evaluation");
    await userEvent.keyboard("n");
    expect(router.push).toHaveBeenCalledWith("/app/ask");
  });

  it("never fires while typing", async () => {
    render(
      <>
        <Shortcuts />
        <input aria-label="field" />
      </>,
    );
    await userEvent.click(screen.getByLabelText("field"));
    await userEvent.keyboard("gen?");
    expect(router.push).not.toHaveBeenCalled();
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});

describe("toasts", () => {
  it("shows a confirmation and dismisses it", () => {
    vi.useFakeTimers();
    try {
      render(<Toaster />);
      act(() => toast("History cleared"));
      expect(screen.getByText("History cleared")).toBeInTheDocument();
      act(() => vi.advanceTimersByTime(3000));
      expect(screen.queryByText("History cleared")).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it("confirms a copy, or says the clipboard is unavailable", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    render(
      <>
        <Toaster />
        <CopyButton value="req-1" label="Copy request id" confirmation="Request id copied" />
      </>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Copy request id" }));
    expect(writeText).toHaveBeenCalledWith("req-1");
    expect(await screen.findByText("Request id copied")).toBeInTheDocument();

    writeText.mockRejectedValueOnce(new Error("denied"));
    await userEvent.click(screen.getByRole("button", { name: "Copied" }));
    expect(await screen.findByText("The clipboard is not available here")).toBeInTheDocument();
  });
});
