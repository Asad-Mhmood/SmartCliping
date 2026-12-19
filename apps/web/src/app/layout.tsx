import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Clip Strategist",
  description: "Topic-aware short-form clip extraction from long-form video.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <nav className="border-b border-gray-800 px-6 py-3 flex items-center gap-6">
          <a href="/" className="text-brand-500 font-semibold text-lg tracking-tight">
            Clip Strategist
          </a>
          <a href="/" className="text-gray-400 hover:text-gray-100 text-sm">Upload</a>
          <a href="/evaluation" className="text-gray-400 hover:text-gray-100 text-sm">Evaluation</a>
        </nav>
        <main className="max-w-5xl mx-auto px-4 py-8">{children}</main>
      </body>
    </html>
  );
}
