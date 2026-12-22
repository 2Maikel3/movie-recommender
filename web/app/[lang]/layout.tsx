import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Logo } from "@/components/Logo";
import { isLang, LANGS, t } from "@/lib/i18n";
import "../globals.css";

export const metadata: Metadata = {
  title: "Movie Finder",
  description: "Natural-language film discovery.",
};

export function generateStaticParams() {
  return LANGS.map((lang) => ({ lang }));
}

export default async function LangLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ lang: string }>;
}) {
  const { lang } = await params;
  if (!isLang(lang)) notFound();
  const dict = t(lang);
  const other = lang === "es" ? "en" : "es";

  return (
    <html lang={lang}>
      <body>
        <header className="mx-auto flex max-w-6xl items-center justify-between px-5 py-5">
          <Link
            href={`/${lang}`}
            className="flex items-center gap-2 font-display text-xl tracking-tight text-text hover:text-accent"
          >
            <Logo className="h-6 w-auto text-accent" />
            <span>
              Movie<span className="text-accent">Finder</span>
            </span>
          </Link>
          <Link
            href={`/${other}`}
            className="rounded-full border border-line px-3 py-1 text-sm text-muted hover:border-accent hover:text-text"
            hrefLang={other}
          >
            {dict.language}
          </Link>
        </header>
        <main className="mx-auto max-w-6xl px-5 pb-24">{children}</main>
        <footer className="mx-auto max-w-6xl px-5 pb-10 text-xs leading-relaxed text-muted">
          {dict.attribution}
        </footer>
      </body>
    </html>
  );
}
