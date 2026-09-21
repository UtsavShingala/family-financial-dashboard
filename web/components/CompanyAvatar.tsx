// A company's badge: two initials on a colour picked from its name, so the same company always
// looks the same everywhere. Drawn locally: no logo service is asked, so nobody outside learns
// which companies the family holds, and it works for all ~7,000 listed names on day one.
// The colours stay clear of green and red (reserved for price direction) and all carry white
// text at 4.5:1 or better.

const COLOURS = ["#1f56a3", "#0e6b70", "#6a3d9a", "#8a5300", "#475569", "#3b3d9e", "#7c3160", "#5a4636"];

const SKIP = new Set(["the", "of", "and", "&", "ltd", "ltd.", "limited", "pvt", "private", "co", "co."]);

export function initials(name: string, symbol?: string | null): string {
  const words = name
    .replace(/-\$$/, "")
    .replace(/[()]/g, " ")
    .split(/\s+/)
    .filter((w) => w && !SKIP.has(w.toLowerCase()) && /[A-Za-z]/.test(w));
  if (words.length >= 2) return (words[0][0] + words[1][0]).toUpperCase();
  const one = words[0] ?? symbol ?? "?";
  return one.slice(0, 2).toUpperCase();
}

function colourOf(key: string): string {
  let h = 0;
  for (let i = 0; i < key.length; i++) h = (h * 31 + key.charCodeAt(i)) >>> 0;
  return COLOURS[h % COLOURS.length];
}

const SIZE = {
  sm: "h-7 w-7 rounded-md text-[0.6875rem]",
  md: "h-9 w-9 rounded-lg text-[0.8125rem]",
  lg: "h-12 w-12 rounded-xl text-base",
} as const;

export function CompanyAvatar({
  name,
  symbol,
  size = "md",
}: {
  name: string;
  symbol?: string | null;
  size?: keyof typeof SIZE;
}) {
  return (
    <span
      aria-hidden
      className={`grid shrink-0 select-none place-items-center font-bold tracking-tight text-white ${SIZE[size]}`}
      style={{ background: colourOf(symbol || name) }}
    >
      {initials(name, symbol)}
    </span>
  );
}
