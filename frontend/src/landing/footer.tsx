import Link from "next/link";

import { Wordmark } from "@/components/shell/wordmark";
import { brand } from "@/config/brand";

export function Footer() {
  return (
    <footer className="relative border-t border-line bg-surface/80 px-5 py-14 backdrop-blur md:px-12 lg:pl-44">
      <div className="flex flex-col justify-between gap-10 md:flex-row">
        <div className="max-w-[46ch]">
          <Wordmark size={26} />
          <p className="mt-4 text-body text-muted">{brand.description}</p>
          <p className="mt-3 text-body-s text-muted">{brand.corpusNotice}</p>
        </div>
        <nav aria-label="Footer" className="flex gap-10 text-body">
          <ul className="flex flex-col gap-2">
            <li>
              <Link href="/app" className="hover:underline">
                Workspace
              </Link>
            </li>
            <li>
              <Link href="/app/knowledge" className="hover:underline">
                Knowledge
              </Link>
            </li>
            <li>
              <Link href="/app/evaluation" className="hover:underline">
                Evaluation
              </Link>
            </li>
            <li>
              <Link href="/app/how-it-works" className="hover:underline">
                How it decides
              </Link>
            </li>
          </ul>
        </nav>
      </div>
    </footer>
  );
}
