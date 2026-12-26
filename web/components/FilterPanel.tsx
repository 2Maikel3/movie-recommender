import Link from "next/link";
import type { ReactNode } from "react";
import { genreLabel, languageLabel, t } from "@/lib/i18n";
import type { Lang } from "@/lib/package/types";
import { hasFilters, type FilterOptions, type Filters } from "@/lib/search/filters";

const RATINGS = [6, 7, 7.5, 8];

function Chip({
  name,
  value,
  checked,
  label,
}: {
  name: string;
  value: string;
  checked: boolean;
  label: string;
}) {
  return (
    <label className="cursor-pointer">
      <input
        type="checkbox"
        name={name}
        value={value}
        defaultChecked={checked}
        className="peer sr-only"
      />
      <span className="inline-block rounded-full border border-line px-3 py-1 text-xs text-muted transition hover:border-accent hover:text-text peer-checked:border-accent peer-checked:bg-accent-soft peer-checked:text-accent peer-focus-visible:outline-2 peer-focus-visible:outline-accent">
        {label}
      </span>
    </label>
  );
}

function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <fieldset className="min-w-0">
      <legend className="mb-2 text-xs font-medium uppercase tracking-wider text-muted">
        {title}
      </legend>
      {children}
    </fieldset>
  );
}

const selectClass =
  "w-full rounded-lg border border-line bg-ink px-3 py-2 text-sm text-text outline-none focus:border-accent";

/** Filters as plain form fields: they submit with the query, no JavaScript needed. */
export function FilterPanel({
  lang,
  query,
  filters,
  options,
}: {
  lang: Lang;
  query: string;
  filters: Filters;
  options: FilterOptions;
}) {
  const dict = t(lang);
  const cleared = new URLSearchParams();
  if (query) cleared.set("q", query);
  if (filters.media) cleared.set("media", filters.media);
  const active = [
    filters.genres.length,
    filters.moods.length,
    filters.providers.length,
    filters.yearFrom !== undefined || filters.yearTo !== undefined ? 1 : 0,
    filters.duration ? 1 : 0,
    filters.seasons ? 1 : 0,
    filters.language ? 1 : 0,
    filters.minRating !== undefined ? 1 : 0,
  ].reduce((a, b) => a + b, 0);

  return (
    <details
      open={hasFilters(filters)}
      className="group mt-3 rounded-2xl border border-line bg-panel/60 text-left"
    >
      <summary className="flex cursor-pointer list-none items-center justify-between px-4 py-3 text-sm text-muted hover:text-text">
        <span>
          {dict.filters}
          {active > 0 ? (
            <span className="ml-2 rounded-full bg-accent px-2 py-0.5 text-xs font-semibold text-ink">
              {active}
            </span>
          ) : null}
        </span>
        <span aria-hidden className="transition group-open:rotate-180">
          ▾
        </span>
      </summary>

      <div className="grid gap-6 border-t border-line px-4 py-5">
        {options.moods.length > 0 ? (
          <Group title={dict.mood}>
            <div className="flex flex-wrap gap-2">
              {options.moods.map((mood) => (
                <Chip
                  key={mood.id}
                  name="mood"
                  value={mood.id}
                  checked={filters.moods.includes(mood.id)}
                  label={mood.label[lang]}
                />
              ))}
            </div>
          </Group>
        ) : null}

        <Group title={dict.genre}>
          <div className="flex flex-wrap gap-2">
            {options.genres.map((genre) => (
              <Chip
                key={genre}
                name="g"
                value={genre}
                checked={filters.genres.includes(genre)}
                label={genreLabel(genre, lang)}
              />
            ))}
          </div>
        </Group>

        {options.providers.length > 0 ? (
          <Group title={dict.platform}>
            <div className="flex flex-wrap gap-2">
              {options.providers.map((provider) => (
                <Chip
                  key={provider}
                  name="p"
                  value={provider}
                  checked={filters.providers.includes(provider)}
                  label={provider}
                />
              ))}
            </div>
          </Group>
        ) : null}

        <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
          <label className="grid gap-1 text-xs text-muted">
            {dict.decadeFrom}
            <select name="from" defaultValue={filters.yearFrom ?? ""} className={selectClass}>
              <option value="">{dict.any}</option>
              {options.decades.map((decade) => (
                <option key={decade} value={decade}>
                  {decade}s
                </option>
              ))}
            </select>
          </label>
          <label className="grid gap-1 text-xs text-muted">
            {dict.decadeTo}
            <select name="to" defaultValue={filters.yearTo ?? ""} className={selectClass}>
              <option value="">{dict.any}</option>
              {options.decades.map((decade) => (
                <option key={decade} value={decade + 9}>
                  {decade}s
                </option>
              ))}
            </select>
          </label>
          {filters.media === "tv" ? (
            <label className="grid gap-1 text-xs text-muted">
              {dict.seasons}
              <select name="seas" defaultValue={filters.seasons ?? ""} className={selectClass}>
                <option value="">{dict.any}</option>
                {(["one", "few", "many"] as const).map((s) => (
                  <option key={s} value={s}>
                    {dict.seasonOptions[s]}
                  </option>
                ))}
              </select>
            </label>
          ) : (
          <label className="grid gap-1 text-xs text-muted">
            {dict.duration}
            <select name="dur" defaultValue={filters.duration ?? ""} className={selectClass}>
              <option value="">{dict.any}</option>
              {(["short", "medium", "long"] as const).map((d) => (
                <option key={d} value={d}>
                  {dict.durations[d]}
                </option>
              ))}
            </select>
          </label>
          )}
          <label className="grid gap-1 text-xs text-muted">
            {dict.originalLanguage}
            <select name="ol" defaultValue={filters.language ?? ""} className={selectClass}>
              <option value="">{dict.any}</option>
              {options.languages.map((code) => (
                <option key={code} value={code}>
                  {languageLabel(code, lang)}
                </option>
              ))}
            </select>
          </label>
          <label className="grid gap-1 text-xs text-muted">
            {dict.minRating}
            <select name="rating" defaultValue={filters.minRating ?? ""} className={selectClass}>
              <option value="">{dict.any}</option>
              {RATINGS.map((r) => (
                <option key={r} value={r}>
                  ★ {r}+
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="flex items-center justify-end gap-4">
          <Link
            href={`/${lang}/search?${cleared}`}
            className="text-sm text-muted hover:text-accent"
          >
            {dict.clear}
          </Link>
          <button
            type="submit"
            className="rounded-xl bg-accent px-5 py-2 text-sm font-semibold text-ink transition hover:brightness-110"
          >
            {dict.apply}
          </button>
        </div>
      </div>
    </details>
  );
}
