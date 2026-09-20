// Small presentational primitives shared by every page. No data fetching in here.
// Text sizes come from the named type scale in globals.css (t-display, t-overline, ...).

export function Card({
  children,
  className = "",
  as: Tag = "div",
  style,
}: {
  children: React.ReactNode;
  className?: string;
  as?: "div" | "article" | "section" | "header";
  style?: React.CSSProperties;
}) {
  return (
    <Tag style={style} className={`rounded-2xl border border-line bg-surface shadow-card ${className}`}>
      {children}
    </Tag>
  );
}

/** Neutral chip. Event types deliberately carry no colour: there are 15 of them. */
export function Chip({ children, title }: { children: React.ReactNode; title?: string }) {
  return (
    <span
      title={title}
      className="inline-flex items-center gap-1 rounded-md border border-line bg-surface-2 px-2 py-0.5 text-xs font-semibold text-ink-2"
    >
      {children}
    </span>
  );
}

export function SectionTitle({
  icon,
  children,
  aside,
}: {
  icon?: React.ReactNode;
  children: React.ReactNode;
  aside?: React.ReactNode;
}) {
  return (
    <div className="flex items-center justify-between gap-3">
      <h2 className="t-overline flex items-center gap-2">
        {icon}
        {children}
      </h2>
      {aside}
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  children,
}: {
  title: React.ReactNode;
  subtitle?: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
      <div className="min-w-0">
        <h1 className="t-display">{title}</h1>
        {subtitle && <p className="t-lede mt-2 max-w-3xl">{subtitle}</p>}
      </div>
      {children}
    </div>
  );
}

/** Stat tile contract: label · value · optional hint. Big values use proportional figures. */
export function StatTile({
  label,
  value,
  hint,
  tone,
  size = "lg",
}: {
  label: string;
  value: React.ReactNode;
  hint?: React.ReactNode;
  tone?: "up" | "down";
  size?: "lg" | "md";
}) {
  const color = tone === "up" ? "!text-up" : tone === "down" ? "!text-down" : "";
  return (
    <div className="min-w-0">
      <div className="t-overline">{label}</div>
      <div className={`mt-2 ${size === "lg" ? "t-figure-lg" : "t-figure-md"} ${color}`}>{value}</div>
      {hint && <div className="t-meta mt-1.5">{hint}</div>}
    </div>
  );
}

export const controlClass =
  "h-10 rounded-lg border border-line bg-surface px-3 text-[0.9375rem] font-medium outline-none transition-colors hover:border-line-strong focus:border-accent";

export const segmentWrap = "inline-flex h-10 rounded-lg border border-line bg-surface p-1 text-[0.9375rem]";
export const segmentBtn = (on: boolean) =>
  `rounded-md px-3.5 transition-colors ${
    on ? "bg-accent font-semibold text-on-accent shadow-sm" : "font-medium text-ink-3 hover:text-ink"
  }`;
