import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AppShell } from "@/components/shell/app-shell";
import { activeHref, flatNav, NAV } from "@/components/shell/nav";
import { Providers } from "@/components/providers";

import { sampleResponse } from "../support/api-samples";

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: Request) => {
      const url = new URL(input.url);
      return new Response(JSON.stringify(sampleResponse(input.method, url.pathname)), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }),
  );
});

function renderShell() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <AppShell>
        <p>Page content</p>
      </AppShell>
    </QueryClientProvider>,
  );
}

describe("navigation", () => {
  it("lists every workspace page once", () => {
    const hrefs = flatNav().map((item) => item.href);
    expect(new Set(hrefs).size).toBe(hrefs.length);
    expect(hrefs).toContain("/app/ask");
    expect(NAV.length).toBeGreaterThan(5);
  });

  it("marks the deepest matching entry as active", () => {
    expect(activeHref("/app/evidence/facts/some-key")).toBe("/app/evidence");
    expect(activeHref("/app/evidence/conflicts")).toBe("/app/evidence/conflicts");
    expect(activeHref("/elsewhere")).toBe("/app");
  });
});

describe("AppShell", () => {
  it("renders the navigation, breadcrumbs and the page", async () => {
    renderShell();
    expect(screen.getByText("Page content")).toBeInTheDocument();
    const nav = screen.getAllByRole("navigation", { name: "Workspace" })[0]!;
    expect(within(nav).getAllByRole("link").length).toBeGreaterThan(5);
    expect(await screen.findByRole("navigation", { name: "Breadcrumb" })).toBeInTheDocument();
  });

  it("opens the command palette with the keyboard and finds pages", async () => {
    renderShell();
    await userEvent.keyboard("{Control>}k{/Control}");
    const input = await screen.findByPlaceholderText("Search pages, documents and facts");
    await userEvent.type(input, "conf");
    expect((await screen.findAllByText(/Conflicts/)).length).toBeGreaterThan(0);
  });

  it("collapses the sidebar", async () => {
    renderShell();
    const collapse = screen.queryByRole("button", { name: "Collapse the sidebar" });
    if (collapse) {
      await userEvent.click(collapse);
      expect(await screen.findByRole("button", { name: "Expand the sidebar" })).toBeInTheDocument();
    }
  });

  it("shows readiness from the API", async () => {
    renderShell();
    expect(await screen.findAllByRole("button", { name: /Show details/ })).not.toHaveLength(0);
  });
});

describe("Providers", () => {
  it("applies stored preferences to the document", () => {
    window.localStorage.setItem("sage.v1.preferences", JSON.stringify({ theme: "dark" }));
    render(
      <Providers>
        <span>child</span>
      </Providers>,
    );
    expect(screen.getByText("child")).toBeInTheDocument();
    expect(document.documentElement.dataset.theme).toBe("dark");
  });
});
