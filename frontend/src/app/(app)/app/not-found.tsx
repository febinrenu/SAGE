import Link from "next/link";

import { PageBody } from "@/components/shell/page";
import { buttonClass } from "@/components/ui/button";

export default function WorkspaceNotFound() {
  return (
    <PageBody>
      <div className="flex flex-col items-start gap-4 py-16">
        <p className="font-mono text-mono-s text-muted">404</p>
        <h1 className="text-display-l">Nothing here.</h1>
        <p className="max-w-[55ch] text-body text-muted">
          This page does not exist, or what it would show is not published for customers. The two look the same on
          purpose.
        </p>
        <Link href="/app" className={buttonClass("ink", "m")}>
          Back to the overview
        </Link>
      </div>
    </PageBody>
  );
}
