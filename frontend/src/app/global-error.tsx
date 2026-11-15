"use client";

/**
 * Last-resort boundary when the root layout itself fails. It replaces the whole document, so
 * it carries its own minimal styles and depends on nothing else in the app.
 */
export default function GlobalError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <html lang="en">
      <body
        style={{
          margin: 0,
          minHeight: "100dvh",
          display: "grid",
          placeItems: "center",
          background: "#ede9e6",
          color: "#0d0e0e",
          fontFamily: "system-ui, sans-serif",
        }}
      >
        <main style={{ maxWidth: 560, padding: 24 }}>
          <p style={{ fontFamily: "ui-monospace, monospace", fontSize: 13, color: "#5c6366" }}>500</p>
          <h1 style={{ fontSize: 40, lineHeight: 1.1, margin: "12px 0 16px", fontWeight: 500 }}>Something broke on our side.</h1>
          <p style={{ fontSize: 18, lineHeight: 1.5, color: "#5c6366" }}>
            The page could not be shown. Nothing you did caused this. Try again; if it keeps happening, the reference
            below helps find it in the logs.
          </p>
          {error.digest ? (
            <p style={{ fontFamily: "ui-monospace, monospace", fontSize: 13, color: "#5c6366" }}>Reference {error.digest}</p>
          ) : null}
          <button
            type="button"
            onClick={reset}
            style={{
              marginTop: 24,
              height: 48,
              padding: "0 24px",
              borderRadius: 999,
              border: 0,
              background: "#0d0e0e",
              color: "#ede9e6",
              fontSize: 16,
              cursor: "pointer",
            }}
          >
            Try again
          </button>
        </main>
      </body>
    </html>
  );
}
