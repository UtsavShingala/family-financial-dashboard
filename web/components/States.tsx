import { AlertTriangle, Info } from "@/components/Icons";
import { Card } from "@/components/ui";

/** First load only. On a refetch the previous render is held at reduced opacity instead. */
export function CardSkeletons({ count = 4 }: { count?: number }) {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Loading">
      {Array.from({ length: count }, (_, i) => (
        <Card key={i} className="p-6">
          <div className="grid gap-8 md:grid-cols-[minmax(0,1fr)_250px]">
            <div className="space-y-3.5">
              <div className="skeleton h-5 w-2/5" />
              <div className="skeleton h-3.5 w-3/5" />
              <div className="skeleton h-4 w-full" />
              <div className="skeleton h-4 w-4/5" />
            </div>
            <div className="space-y-3.5">
              <div className="skeleton h-9 w-28" />
              <div className="skeleton h-2.5 w-full" />
            </div>
          </div>
        </Card>
      ))}
    </div>
  );
}

export function Loading({ what = "Loading" }: { what?: string }) {
  return <p className="t-meta py-12 text-center">{what}…</p>;
}

export function ErrorNote({ message }: { message: string }) {
  return (
    <div className="flex items-start gap-3 rounded-2xl border border-line bg-warn-wash p-5">
      <AlertTriangle className="mt-0.5 h-5 w-5 text-warn-ink" />
      <div>
        <p className="font-bold text-ink">This could not be loaded</p>
        <p className="mt-1 text-sm text-ink-2">{message}. Check that the API is running on port 8210.</p>
      </div>
    </div>
  );
}

export function Empty({ title, children }: { title?: string; children: React.ReactNode }) {
  return (
    <div className="rounded-2xl border border-dashed border-line-strong px-6 py-14 text-center">
      {title && <p className="text-lg font-bold text-ink">{title}</p>}
      <p className="mt-1.5 text-sm text-ink-3">{children}</p>
    </div>
  );
}

/** The standing reminder of what this tool is and is not. */
export function Honesty() {
  return (
    <div className="t-meta flex items-start gap-2.5 leading-relaxed">
      <Info className="mt-0.5" />
      <p>
        This shows what companies told the stock exchange and how large each event is next to the
        company itself. It does not predict where a share price goes next, and a large ratio on a
        thinly traded stock is not an opportunity by itself.
      </p>
    </div>
  );
}
