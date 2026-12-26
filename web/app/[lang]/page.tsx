import Link from "next/link";
import { notFound } from "next/navigation";
import { MediaTabs } from "@/components/MediaTabs";
import { SearchBox } from "@/components/SearchBox";
import { isLang, t } from "@/lib/i18n";
import { getPackage } from "@/lib/package/load";
import { hasSeries } from "@/lib/search/audience";

export default async function Home({
  params,
}: {
  params: Promise<{ lang: string }>;
}) {
  const { lang } = await params;
  if (!isLang(lang)) notFound();
  const dict = t(lang);
  const tabs = hasSeries(await getPackage());

  return (
    <section className="rise mx-auto flex max-w-3xl flex-col items-center pt-16 text-center sm:pt-28">
      <h1 className="font-display text-4xl leading-tight tracking-tight sm:text-6xl">
        {dict.tagline}
      </h1>
      <p className="mt-5 max-w-xl text-base text-muted sm:text-lg">{dict.sub}</p>
      <div className="mt-10 w-full">
        {tabs ? <MediaTabs lang={lang} active="all" /> : null}
        <SearchBox lang={lang} />
      </div>
      <div className="mt-8 flex flex-wrap items-center justify-center gap-2 text-sm">
        <span className="text-muted">{dict.tryThese}:</span>
        {dict.examples.map((example) => (
          <Link
            key={example}
            href={`/${lang}/search?q=${encodeURIComponent(example)}`}
            className="rounded-full border border-line px-3 py-1 text-muted transition hover:border-accent hover:text-text"
          >
            {example}
          </Link>
        ))}
      </div>
    </section>
  );
}
