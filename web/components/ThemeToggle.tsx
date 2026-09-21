"use client";

import { useSyncExternalStore } from "react";
import { Moon, Sun } from "@/components/Icons";
import { THEME_KEY as KEY } from "@/lib/theme";

// Cream is the default for everyone, whatever the operating system is set to. Dark is an
// explicit choice: a `data-theme="dark"` stamp on <html>, remembered in localStorage and
// re-applied before first paint by the inline script in layout.tsx.

const listeners = new Set<() => void>();

function current(): "light" | "dark" {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

function subscribe(cb: () => void) {
  listeners.add(cb);
  return () => {
    listeners.delete(cb);
  };
}

export function ThemeToggle({
  className = "grid h-9 w-9 place-items-center rounded-lg text-ink-3 transition-colors hover:bg-surface-2 hover:text-ink",
  withLabel = false,
}: {
  className?: string;
  /** Show the words beside the icon (the sidebar does; the phone bar does not). */
  withLabel?: boolean;
}) {
  // the server snapshot is "light"; the stored choice arrives on hydration, no state-in-effect
  const theme = useSyncExternalStore(subscribe, current, () => "light" as const);
  const next = theme === "dark" ? "light" : "dark";
  return (
    <button
      type="button"
      onClick={() => {
        if (next === "dark") document.documentElement.dataset.theme = "dark";
        else delete document.documentElement.dataset.theme;
        try {
          localStorage.setItem(KEY, next);
        } catch {
          // private mode: the choice simply lasts for this page view
        }
        listeners.forEach((l) => l());
      }}
      aria-label={`Switch to the ${next} theme`}
      title={`Switch to the ${next} theme`}
      className={className}
    >
      {theme === "dark" ? <Sun /> : <Moon />}
      {withLabel && <span className="truncate rail:hidden">{theme === "dark" ? "Light theme" : "Dark theme"}</span>}
    </button>
  );
}
