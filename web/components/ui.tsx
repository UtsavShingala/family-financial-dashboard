// Small presentational primitives shared by every page. No data fetching in here.

export function Card({
  children,
  className = "",
  as: Tag = "div",
}: {
  children: React.ReactNode;
  className?: string;
  as?: "div" | "article" | "section" | "header";
}) {
  return (
    <Tag className={`rounded-xl border border-line bg-surface shadow-card ${className}`}>{children}</Tag>
  );
}

/** Neutral chip. Event types deliberately carry no colour: there are 15 of them. */
export function Chip({ children, title }: { children: React.ReactNode; title?: string }) {
  return (
    <span
      title={title}
      className="inline-flex items-center gap-1 rounded-md border border-line bg-surface-2 px-1.5 py-0.5 text-[11px] font-medium text-ink-2"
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
      <h2 className="flex items-center gap-2 text-[13px] font-semibold uppercase tracking-wider text-ink-3">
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
    <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
      <div className="min-w-0">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-ink-2">{subtitle}</p>}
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
}: {
  label: string;
  value: React.ReactNode;
  hint?: React.ReactNode;
  tone?: "up" | "down";
}) {
  const color = tone === "up" ? "text-up" : tone === "down" ? "text-down" : "text-ink";
  return (
    <div className="min-w-0">
      <div className="text-[11px] font-medium uppercase tracking-wider text-ink-3">{label}</div>
      <div className={`mt-1 text-xl font-semibold leading-tight ${color}`}>{value}</div>
      {hint && <div className="mt-1 text-xs leading-snug text-ink-3">{hint}</div>}
    </div>
  );
}

export const controlClass =
  "h-9 rounded-lg border border-line bg-surface px-2.5 text-sm outline-none transition-colors hover:border-line-strong focus:border-accent";
