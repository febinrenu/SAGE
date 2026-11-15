import Image from "next/image";

import type { Theme } from "@/design/tokens";

/**
 * The scene without WebGL (reduced motion, no GPU, a device too slow, or before the scene has
 * loaded): a still rendered from the scene itself, in the reader's theme. Decorative only;
 * every idea is in the page text. Rendered by a dev script from the live scene, not stock art.
 */
export function StaticPoster({ theme }: { theme: Theme }) {
  return (
    <div className="absolute inset-0 overflow-hidden">
      <Image
        src={theme === "dark" ? "/landing/poster-dark.jpg" : "/landing/poster-light.jpg"}
        alt=""
        aria-hidden
        fill
        priority={false}
        unoptimized
        sizes="100vw"
        className="object-cover object-[78%_50%] opacity-95"
      />
    </div>
  );
}
