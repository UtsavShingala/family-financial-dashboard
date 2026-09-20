import { EventCard } from "@/components/EventCard";
import { TierLegend } from "@/components/RatioMeter";
import { CardSkeletons, Empty, ErrorNote, Honesty } from "@/components/States";
import { Card, SectionTitle, StatTile } from "@/components/ui";
import type { ApiState } from "@/components/useApi";
import type { EventsResponse, FilingEvent } from "@/lib/types";

function summarise(events: FilingEvent[]) {
  const sized = events.filter((e) => e.score.order_to_mcap !== null);
  const large = sized.filter((e) => (e.score.order_to_mcap ?? 0) >= 0.15);
  const traded = events.filter((e) => e.moved);
  const beat = traded.filter((e) => (e.moved?.vs_market_pct ?? 0) > 0);
  return { total: events.length, sized: sized.length, large: large.length, traded: traded.length, beat: beat.length };
}

/** Summary strip + ranked cards + the "how to read this" rail. Shared by Today and Worth a look. */
export function EventList({
  state,
  showDate = false,
  emptyText,
}: {
  state: ApiState<EventsResponse>;
  showDate?: boolean;
  emptyText: string;
}) {
  const { data, error, loading, stale } = state;
  const events = data?.events ?? [];
  const s = summarise(events);

  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_260px]">
      <div className={`min-w-0 space-y-4 transition-opacity ${stale ? "opacity-50" : ""}`}>
        {error && <ErrorNote message={error} />}
        {loading && <CardSkeletons />}
        {data && events.length === 0 && <Empty title="Nothing here">{emptyText}</Empty>}
        {events.length > 0 && (
          <>
            <Card className="grid grid-cols-2 gap-x-6 gap-y-4 p-4 sm:grid-cols-4 sm:p-5">
              <StatTile label="Filings that matter" value={s.total} hint="after the noise filter" />
              <StatTile label="Sized" value={s.sized} hint="value found in the filing" />
              <StatTile label="Large for the company" value={s.large} hint="15% of its value or more" />
              <StatTile
                label="Beat the market"
                value={s.traded ? `${s.beat} of ${s.traded}` : "—"}
                hint={s.traded ? "of those that have traded since" : "none have traded yet"}
              />
            </Card>
            <div className="space-y-3">
              {events.map((e) => (
                <EventCard key={e.id} e={e} showDate={showDate} />
              ))}
            </div>
          </>
        )}
      </div>

      <aside className="space-y-6 lg:sticky lg:top-20 lg:self-start">
        <div className="space-y-3">
          <SectionTitle>How to read this</SectionTitle>
          <p className="text-xs leading-relaxed text-ink-2">
            Each filing is ranked by its size <em>next to the company</em>, not by the rupee amount.
            A ₹161 crore order is huge for a ₹114 crore company and a footnote for a giant.
          </p>
          <TierLegend />
        </div>
        <div className="space-y-2">
          <SectionTitle>Price moves</SectionTitle>
          <p className="text-xs leading-relaxed text-ink-2">
            <span className="font-medium text-up">Green</span> and{" "}
            <span className="font-medium text-down">red</span> appear only where a share price
            actually went up or down after the filing. The size of an event is never coloured as
            good or bad.
          </p>
        </div>
        <Honesty />
      </aside>
    </div>
  );
}
