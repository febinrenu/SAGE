import ReactMarkdown from "react-markdown";
import rehypeSanitize from "rehype-sanitize";
import remarkGfm from "remark-gfm";

/**
 * Renders Markdown from the API (evaluation reports). Raw HTML is never rendered and the
 * output is sanitised, so a report cannot inject markup or scripts.
 */
export function Markdown({ children }: { children: string }) {
  return (
    <div className="markdown text-body [&_a]:underline [&_code]:rounded-xs [&_code]:bg-surface-sunken [&_code]:px-1 [&_code]:font-mono [&_code]:text-mono-s [&_h1]:mb-3 [&_h1]:text-title-l [&_h2]:mt-8 [&_h2]:mb-3 [&_h2]:text-title-m [&_h3]:mt-6 [&_h3]:mb-2 [&_h3]:font-medium [&_li]:my-1 [&_ol]:list-decimal [&_ol]:pl-5 [&_p]:my-3 [&_table]:my-4 [&_table]:w-full [&_table]:text-body-s [&_td]:border-b [&_td]:border-line [&_td]:px-2 [&_td]:py-1.5 [&_th]:border-b [&_th]:border-line-strong [&_th]:px-2 [&_th]:py-1.5 [&_th]:text-left [&_th]:font-medium [&_ul]:list-disc [&_ul]:pl-5">
      <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeSanitize]} skipHtml>
        {children}
      </ReactMarkdown>
    </div>
  );
}
