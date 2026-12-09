import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "GramBiz AI — Rural & Small-Town Business Intelligence",
  description:
    "Data-driven market intelligence, geospatial analysis, feasibility modeling, demand forecasting, and government scheme guidance for Indian entrepreneurs.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full flex flex-col font-sans">{children}</body>
    </html>
  );
}
