export function Loading({ what = "Loading" }: { what?: string }) {
  return <p className="py-10 text-center text-sm text-zinc-500">{what}…</p>;
}

export function ErrorNote({ message }: { message: string }) {
  return (
    <p className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
      Could not load this: {message}. Is the API running on port 8000?
    </p>
  );
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <p className="py-10 text-center text-sm text-zinc-500">{children}</p>;
}

/** The standing reminder of what this tool is and is not. */
export function Honesty() {
  return (
    <p className="text-xs leading-relaxed text-zinc-500">
      This shows what companies filed with the exchange and how large each event is compared with the
      size of the company. It does not predict where a share price goes next, and a large ratio on a
      thinly traded stock is not an opportunity by itself.
    </p>
  );
}
