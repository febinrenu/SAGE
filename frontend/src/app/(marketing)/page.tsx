import type { Metadata } from "next";

import { brand } from "@/config/brand";
import { loadLandingData } from "@/landing/data";
import { Landing } from "@/landing/landing";

export const metadata: Metadata = {
  title: { absolute: `${brand.name}: ${brand.tagline}` },
  description: brand.description,
  alternates: { canonical: "/" },
};

export default async function HomePage() {
  const data = await loadLandingData();
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    name: brand.name,
    description: brand.description,
    applicationCategory: "BusinessApplication",
  };
  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, "\\u003c") }} />
      <Landing data={data} />
    </>
  );
}
