"use client";

import { useState } from "react";

const BASE = "https://image.tmdb.org/t/p/w342";

/** Poster with a title-card fallback when the image is missing or fails to load. */
export function Poster({
  path,
  title,
  className = "",
}: {
  path: string | null;
  title: string;
  className?: string;
}) {
  const [failed, setFailed] = useState(false);

  return (
    <div
      className={`relative aspect-[2/3] overflow-hidden rounded-xl border border-line bg-panel ${className}`}
    >
      <div
        aria-hidden
        className="absolute inset-0 flex items-end bg-gradient-to-br from-accent-soft via-panel to-ink p-3"
      >
        <span className="font-display text-lg leading-tight text-text/80">
          {title}
        </span>
      </div>
      {path && !failed ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={`${BASE}${path}`}
          alt={title}
          loading="lazy"
          onError={() => setFailed(true)}
          className="absolute inset-0 h-full w-full object-cover"
        />
      ) : null}
    </div>
  );
}
