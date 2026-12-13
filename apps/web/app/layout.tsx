import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "GramBiz AI — Hyperlocal Business Intelligence for India",
    template: "%s | GramBiz AI",
  },
  description:
    "Data-driven hyperlocal market intelligence, geospatial competitor discovery, DBSCAN spatial clustering, and financial feasibility modeling for small-town and rural Indian entrepreneurs.",
  applicationName: "GramBiz AI",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full flex flex-col bg-[var(--background)] text-[var(--foreground)] font-sans selection:bg-emerald-500/20">
        {children}
      </body>
    </html>
  );
}
