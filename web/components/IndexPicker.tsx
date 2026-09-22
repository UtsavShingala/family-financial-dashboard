"use client";

import { controlClass } from "@/components/ui";
import { useApi } from "@/components/useApi";

// One filter, the same on every list page: show everything, or only the companies in one NSE
// index. Nine options is too many for a segmented control, so it is a plain select.

export interface IndexChoice {
  key: string;
  label: string;
  count: number | null;
}

export const ALL_INDEX = "all";

/** The options, fetched once and cached by the API layer; empty until they arrive. */
export function useIndexes(): IndexChoice[] {
  const { data } = useApi<{ indexes: IndexChoice[] }>("/indexes");
  return data?.indexes ?? [];
}

export function IndexPicker({
  value,
  onChange,
  options,
}: {
  value: string;
  onChange: (key: string) => void;
  options: IndexChoice[];
}) {
  return (
    <label className="flex items-center gap-2">
      <span className="t-overline">Index</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className={controlClass}
        aria-label="Which companies to show"
      >
        {(options.length ? options : [{ key: ALL_INDEX, label: "All listed", count: null }]).map((o) => (
          <option key={o.key} value={o.key}>
            {o.label}
            {o.count ? ` (${o.count})` : ""}
          </option>
        ))}
      </select>
    </label>
  );
}
