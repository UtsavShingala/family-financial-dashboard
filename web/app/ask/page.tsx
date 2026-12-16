"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Card, PageHeader } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { ApiError, ask, type AskEvent } from "@/lib/api";

// The co-pilot: a question in plain words, answered from the same numbers as the other pages,
// line by line as they are worked out. The conversation lives in this tab only; nothing is saved.

type Line = Extract<AskEvent, { event: "line" }>;
type Source = Extract<AskEvent, { event: "link" }>;

interface Turn {
  id: number;
  q: string;
  title: string | null;
  outcome: string | null;
  lines: Line[];
  links: Source[];
  summary: string | null;
  done: boolean;
  error: string | null;
}

/** The only markup an answer uses is **bold**. */
function Rich({ text }: { text: string }) {
  return text.split("**").map((part, i) => (i % 2 ? <strong key={i} className="text-ink">{part}</strong> : part));
}

/** Consecutive list items share one list. */
function Lines({ lines }: { lines: Line[] }) {
  const blocks: { item: boolean; lines: Line[] }[] = [];
  for (const l of lines) {
    const last = blocks.at(-1);
    if (last && last.item && l.item) last.lines.push(l);
    else blocks.push({ item: l.item, lines: [l] });
  }
  return blocks.map((b, i) =>
    b.item ? (
      <ul key={i} className="list-disc space-y-1.5 pl-5">
        {b.lines.map((l, k) => (
          <li key={k}>
            <Rich text={l.text} />
          </li>
        ))}
      </ul>
    ) : (
      <p key={i}>
        <Rich text={b.lines[0].text} />
      </p>
    ),
  );
}

function SourceLink({ s }: { s: Source }) {
  const cls = "inline-flex items-center rounded-md border border-line bg-surface-2 px-2 py-0.5 text-xs font-semibold text-accent-ink hover:border-accent";
  return s.href.startsWith("/") ? (
    <Link href={s.href} className={cls}>
      {s.label}
    </Link>
  ) : (
    <a href={s.href} target="_blank" rel="noopener noreferrer" className={cls}>
      {s.label} ↗
    </a>
  );
}

function Answer({ t }: { t: Turn }) {
  return (
    <li className="space-y-3">
      <p className="ml-auto w-fit max-w-[85%] rounded-2xl bg-accent px-4 py-2.5 text-[0.9375rem] font-medium text-on-accent">{t.q}</p>
      <Card className="p-5 sm:p-6">
        <div className="t-overline">{t.title ?? "Looking that up…"}</div>
        <div className="mt-2.5 space-y-2.5 text-[0.9375rem] leading-relaxed text-ink-2" aria-live="polite">
          <Lines lines={t.lines} />
          {t.summary && (
            <p className="border-t border-line pt-2.5">
              <span className="t-meta">In short (worded by a language model, from the lines above): </span>
              {t.summary}
            </p>
          )}
          {!t.done && !t.error && <span className="inline-block h-4 w-2 animate-pulse rounded-sm bg-ink-3" aria-label="still answering" />}
          {t.error && <p className="text-down">{t.error}</p>}
        </div>
        {t.links.length > 0 && (
          <div className="mt-4 flex flex-wrap items-center gap-1.5">
            <span className="t-meta">From</span>
            {t.links.map((s) => (
              <SourceLink key={s.href} s={s} />
            ))}
          </div>
        )}
      </Card>
    </li>
  );
}

export default function AskPage() {
  const router = useRouter();
  const { data } = useApi<{ questions: string[]; sends_to_llm: boolean }>("/ask/suggestions");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [text, setText] = useState("");
  const running = useRef<AbortController | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const busy = turns.some((t) => !t.done && !t.error);

  useEffect(() => () => running.current?.abort(), []);
  // follow the answer as it grows, so its end is never left behind the question box
  const grown = turns.reduce((n, t) => n + 1 + t.lines.length + t.links.length, 0);
  useEffect(() => {
    if (grown) bottom.current?.scrollIntoView({ block: "end", behavior: "smooth" });
  }, [grown]);

  async function send(question: string) {
    const q = question.trim();
    if (!q || busy) return;
    setText("");
    const id = turns.length; // turns are only ever added
    const change = (f: (t: Turn) => Partial<Turn>) =>
      setTurns((all) => all.map((t) => (t.id === id ? { ...t, ...f(t) } : t)));
    setTurns((all) => [...all, { id, q, title: null, outcome: null, lines: [], links: [], summary: null, done: false, error: null }]);
    const control = new AbortController();
    running.current = control;
    try {
      await ask(
        q,
        (e) =>
          change((t) => {
            if (e.event === "meta") return { title: e.title, outcome: e.outcome };
            if (e.event === "line") return { lines: [...t.lines, e] };
            if (e.event === "link") return t.links.some((l) => l.href === e.href) ? {} : { links: [...t.links, e] };
            if (e.event === "summary") return { summary: e.text };
            return { done: true, outcome: e.outcome };
          }),
        control.signal,
      );
      change((t) => (t.done ? {} : { error: "The answer was cut off. Please ask again." }));
    } catch (e) {
      if (control.signal.aborted) return;
      if (e instanceof ApiError && e.status === 401) return router.push("/login");
      change(() => ({ error: "No answer came back. Check that the API is running, then ask again." }));
    }
  }

  return (
    <div className="space-y-8">
      <PageHeader
        title="Ask"
        subtitle="Ask about your stocks or the market in your own words, in English or Hinglish. Answers come from this dashboard's numbers and the exchange's filings, with a link to each source."
      />

      {turns.length === 0 && (
        <div className="flex flex-wrap gap-2.5">
          {(data?.questions ?? []).map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => send(q)}
              className="rounded-xl border border-line bg-surface px-4 py-2.5 text-left text-[0.9375rem] font-medium text-ink-2 transition-colors hover:border-accent hover:text-ink"
            >
              {q}
            </button>
          ))}
        </div>
      )}

      {turns.length > 0 && (
        <ol className="space-y-8">
          {turns.map((t) => (
            <Answer key={t.id} t={t} />
          ))}
        </ol>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(text);
        }}
        className="sticky bottom-20 z-10 flex gap-2.5 rounded-2xl border border-line-strong bg-surface p-2 shadow-card focus-within:border-accent md:bottom-4"
      >
        <label htmlFor="ask" className="sr-only">
          Your question
        </label>
        <input
          id="ask"
          value={text}
          onChange={(e) => setText(e.target.value)}
          maxLength={500}
          autoComplete="off"
          placeholder="What if the market falls 20%?"
          className="min-w-0 flex-1 bg-transparent px-3 text-base text-ink !outline-none placeholder:text-ink-3"
        />
        <button
          type="submit"
          disabled={busy || !text.trim()}
          className="h-10 rounded-xl bg-accent px-5 text-[0.9375rem] font-bold text-on-accent transition-opacity hover:opacity-90 disabled:opacity-40"
        >
          Ask
        </button>
      </form>
      <div ref={bottom} />

      <p className="t-meta">
        Facts about the past, never a buy or sell call. Questions are read by rules and a small model on this computer
        {data?.sends_to_llm
          ? ". The question and the answer's lines are then sent to a language model for the one-sentence summary"
          : "; nothing you type leaves it"}
        . The conversation is forgotten when you close the page.
      </p>
    </div>
  );
}
