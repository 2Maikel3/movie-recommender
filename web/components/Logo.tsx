/** Clapperboard mark. Same drawing as app/icon.svg, without the tile. */
export function Logo({ className }: { className?: string }) {
  return (
    <svg viewBox="4 2 24 26" fill="currentColor" className={className} aria-hidden="true">
      <path
        fillRule="evenodd"
        d="M5 15h22v9.5a2.5 2.5 0 0 1-2.5 2.5h-17A2.5 2.5 0 0 1 5 24.5zM13.5 17.5v7l6-3.5z"
      />
      <path
        transform="rotate(-14 5 14)"
        d="M5 8.5h5L7.5 14H5zM14 8.5h4.5L16 14h-4.5zM22.5 8.5H27V14h-7z"
      />
    </svg>
  );
}
