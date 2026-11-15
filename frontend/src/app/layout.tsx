import type { Metadata, Viewport } from "next";
import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import type { ReactNode } from "react";

import { Providers } from "@/components/providers";
import { DemoBanner } from "@/components/shell/demo-banner";
import { brand } from "@/config/brand";
import { BOOT_SCRIPT } from "@/lib/storage/boot-script";

import "./globals.css";

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: { default: `${brand.name}: ${brand.tagline}`, template: `%s | ${brand.name}` },
  description: brand.description,
  applicationName: brand.name,
  alternates: { canonical: "/" },
  openGraph: { type: "website", siteName: brand.name, title: brand.name, description: brand.description },
  twitter: { card: "summary_large_image", title: brand.name, description: brand.description },
};

export const viewport: Viewport = {
  // Light on every system unless the reader picks dark; the browser chrome matches the page.
  themeColor: "#ede9e6",
  colorScheme: "light",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html
      lang="en"
      className={`${GeistSans.variable} ${GeistMono.variable} antialiased`}
      data-theme="light"
      suppressHydrationWarning
    >
      <head>
        {/* Sets the theme before first paint; a fixed string written in this repository. */}
        <script dangerouslySetInnerHTML={{ __html: BOOT_SCRIPT }} />
      </head>
      <body>
        <DemoBanner />
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
