import { NextResponse, type NextRequest } from "next/server";
import { isLang, pickLang } from "@/lib/i18n";

/** Sends visitors to /es or /en by their browser language. */
export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const first = pathname.split("/")[1];
  if (isLang(first)) return NextResponse.next();

  const url = request.nextUrl.clone();
  url.pathname = `/${pickLang(request.headers.get("accept-language"))}${
    pathname === "/" ? "" : pathname
  }`;
  return NextResponse.redirect(url);
}

export const config = {
  matcher: ["/((?!api|_next|favicon.ico|.*\\..*).*)"],
};
