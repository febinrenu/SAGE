import { forwardRef, type ButtonHTMLAttributes } from "react";

import { cn } from "@/lib/cn";

type Variant = "primary" | "ink" | "ghost" | "quiet";
type Size = "s" | "m" | "l";

const variants: Record<Variant, string> = {
  primary: "bg-accent text-accent-ink hover:brightness-95 shadow-hair",
  ink: "bg-ink text-paper hover:bg-charcoal",
  ghost: "border border-line-strong text-text hover:bg-surface-sunken",
  quiet: "text-muted hover:text-text hover:bg-surface-sunken",
};

const sizes: Record<Size, string> = {
  s: "h-8 px-3 text-body-s gap-1.5",
  m: "h-10 px-4 text-body gap-2",
  l: "h-12 px-6 text-body gap-2",
};

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
}

/** Buttons are pills; panels are rounded rectangles. One rule, everywhere. */
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "ghost", size = "m", className, type = "button", ...props },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      className={cn(
        "inline-flex shrink-0 items-center justify-center rounded-pill font-medium whitespace-nowrap",
        "transition-[background-color,color,transform,filter] duration-150 ease-standard active:scale-[0.98]",
        "disabled:pointer-events-none disabled:opacity-45",
        variants[variant],
        sizes[size],
        className,
      )}
      {...props}
    />
  );
});

/** Same look as Button for links (navigation stays a link, not a script). */
export function buttonClass(variant: Variant = "ghost", size: Size = "m", className?: string): string {
  return cn(
    "inline-flex shrink-0 items-center justify-center rounded-pill font-medium whitespace-nowrap",
    "transition-[background-color,color,transform,filter] duration-150 ease-standard active:scale-[0.98]",
    variants[variant],
    sizes[size],
    className,
  );
}
