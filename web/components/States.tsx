import { AlertTriangle, Info } from "@/components/Icons";
import { Card } from "@/components/ui";

/** First load only. On a refetch the previous render is held at reduced opacity instead. */
export function CardSkeletons({ count = 4 }: { count?: number }) {
  return (
    <div className="space-y-3" aria-busy="true" aria-label="Loading">
      {Array.from({ length: count }, (_, i) => (
        <Card key={i} className="p-5">
          <div className="grid gap-6 md:grid-cols-[minmax(0,1fr)_220px]">
            <div className="space-y-3">
              <div className="skeleton h-4 w-2/5" />
              <div className="skeleton h-3 w-3/5" />
              <div className="skeleton h-3 w-full" />
              <div className="skeleton h-3 w-4/5" />
            </div>
            <div className="space-y-3">
              <div className="skeleton h-7 w-24" />
              <div className="skeleton h-2 w-full" />
            </div>
          </div>
        </Card>
      ))}
    </div>
  );
}

export function Loading({ what = "Loading" }: { what?: string }) {
  return <p className="py-12 text-center text-sm text-ink-3">{what}…</p>;
}

export function ErrorNote({ message }: { message: string }) {
  return (
    <div className="flex items-start gap-2 rounded-xl border border-line bg-warn-wash p-4 text-sm text-ink">
      <AlertTriangle className="mt-0.5 h-4 w-4 text-warn-ink" />
      <div>
        <p className="font-medium">This could not be loaded</p>
        <p className="mt-0.5 text-ink-2">{message}. Check that the API is running on port 8000.</p>
      </div>
    </div>
  );
}

export function Empty({ title, children }: { title?: string; children: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-line-strong px-6 py-12 text-center">
      {title && <p className="font-medium">{title}</p>}
      <p className="mt-1 text-sm text-ink-3">{children}</p>
    </div>
  );
}

/** The standing reminder of what this tool is and is not. */
export function Honesty() {
  return (
    <div className="flex items-start gap-2 text-xs leading-relaxed text-ink-3">
      <Info className="mt-0.5 h-3.5 w-3.5" />
      <p>
        This shows what companies told the stock exchange and how large each event is next to the
        company itself. It does not predict where a share price goes next, and a large ratio on a
        thinly traded stock is not an opportunity by itself.
      </p>
    </div>
  );
}
