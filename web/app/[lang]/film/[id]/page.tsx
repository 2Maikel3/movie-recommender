import { notFound } from "next/navigation";
import { TitlePage } from "@/components/TitlePage";
import { isLang } from "@/lib/i18n";

export default async function FilmPage({
  params,
}: {
  params: Promise<{ lang: string; id: string }>;
}) {
  const { lang, id } = await params;
  if (!isLang(lang)) notFound();

  return <TitlePage lang={lang} id={Number(id)} media="movie" />;
}
