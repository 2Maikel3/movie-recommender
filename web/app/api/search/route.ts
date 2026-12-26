import { NextResponse, type NextRequest } from "next/server";
import { getPackage } from "@/lib/package/load";
import { search } from "@/lib/search/engine";
import { parseFilters } from "@/lib/search/filters";

export async function GET(request: NextRequest) {
  const q = (request.nextUrl.searchParams.get("q") ?? "").slice(0, 300);
  const limit = Math.min(Number(request.nextUrl.searchParams.get("limit")) || 20, 50);

  const filters = parseFilters(request.nextUrl.searchParams);

  const result = await search(await getPackage(), q, { limit, filters });

  return NextResponse.json(
    {
      mode: result.mode,
      moods: result.moods,
      feeling: result.feeling,
      understood: result.understood,
      corrected: result.corrected,
      mentioned: result.mentioned.map((f) => f.id),
      hits: result.hits.map((h) => ({ id: h.film.id, media: h.film.media, score: h.score })),
    },
    { headers: { "Cache-Control": "public, s-maxage=3600, stale-while-revalidate=86400" } },
  );
}
