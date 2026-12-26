import { NextResponse } from "next/server";
import { getPackage } from "@/lib/package/load";
import { isMedia } from "@/lib/search/audience";
import { similarTo } from "@/lib/search/engine";

export async function GET(
  request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const { id } = await params;
  const media = new URL(request.url).searchParams.get("media") ?? "movie";
  const similar = isMedia(media) ? similarTo(await getPackage(), Number(id), 20, media) : [];

  if (similar.length === 0) {
    return NextResponse.json({ error: "not found" }, { status: 404 });
  }

  return NextResponse.json(
    { similar: similar.map((s) => ({ id: s.film.id, score: s.score })) },
    { headers: { "Cache-Control": "public, s-maxage=86400, stale-while-revalidate=604800" } },
  );
}
