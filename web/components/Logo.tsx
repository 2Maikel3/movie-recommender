/** White clapperboard on a solid tile. Same drawing as app/icon.svg. */
export function Logo({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <rect width="32" height="32" rx="8" fill="#d9731a" />
      <g fill="#fff">
        <path d="M6 15.5h20V24a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2z" />
        <path
          transform="rotate(-14 6 14)"
          d="M6 9h5l-2.5 5H6zM14 9h4.5L16 14h-4.5zM21.5 9H26v5h-7z"
        />
      </g>
    </svg>
  );
}
