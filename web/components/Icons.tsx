// A small inline icon set (24px grid, 1.75 stroke). No icon dependency, and every icon inherits
// the text colour of its parent, so colour stays a token decision made by the caller.

type P = { className?: string; title?: string };

const HAS_SIZE = /(^|\s)(h|w|size)-/;

function Svg({ className = "", title, children }: P & { children: React.ReactNode }) {
  // An icon is 16px unless the caller sets a size. The default must survive a caller passing
  // only positioning or colour classes: an unsized <svg> renders at the browser default of
  // 300x150, which is how the search icon once filled the top bar.
  const sized = HAS_SIZE.test(className) ? className : `h-4 w-4 ${className}`;
  return (
    <svg
      viewBox="0 0 24 24"
      width="16"
      height="16"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`shrink-0 ${sized}`}
      role={title ? "img" : undefined}
      aria-label={title}
      aria-hidden={title ? undefined : true}
    >
      {children}
    </svg>
  );
}

export const ArrowUpRight = (p: P) => (
  <Svg {...p}>
    <path d="M7 17 17 7M8 7h9v9" />
  </Svg>
);
export const ArrowDownRight = (p: P) => (
  <Svg {...p}>
    <path d="m7 7 10 10M17 8v9H8" />
  </Svg>
);
export const Minus = (p: P) => (
  <Svg {...p}>
    <path d="M6 12h12" />
  </Svg>
);
export const AlertTriangle = (p: P) => (
  <Svg {...p}>
    <path d="M10.3 3.9 2.4 17.5A2 2 0 0 0 4.1 20.5h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z" />
    <path d="M12 9v4M12 17h.01" />
  </Svg>
);
export const FileText = (p: P) => (
  <Svg {...p}>
    <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8Z" />
    <path d="M14 3v5h5M9 13h6M9 17h4" />
  </Svg>
);
export const Search = (p: P) => (
  <Svg {...p}>
    <circle cx="11" cy="11" r="7" />
    <path d="m20 20-3.5-3.5" />
  </Svg>
);
export const Sun = (p: P) => (
  <Svg {...p}>
    <circle cx="12" cy="12" r="4" />
    <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
  </Svg>
);
export const Moon = (p: P) => (
  <Svg {...p}>
    <path d="M20.5 14.5A8.5 8.5 0 0 1 9.5 3.5a8.5 8.5 0 1 0 11 11Z" />
  </Svg>
);
export const ChevronLeft = (p: P) => (
  <Svg {...p}>
    <path d="m15 6-6 6 6 6" />
  </Svg>
);
export const ChevronRight = (p: P) => (
  <Svg {...p}>
    <path d="m9 6 6 6-6 6" />
  </Svg>
);
export const ChevronDown = (p: P) => (
  <Svg {...p}>
    <path d="m6 9 6 6 6-6" />
  </Svg>
);
export const Clock = (p: P) => (
  <Svg {...p}>
    <circle cx="12" cy="12" r="9" />
    <path d="M12 7v5l3 2" />
  </Svg>
);
export const Calendar = (p: P) => (
  <Svg {...p}>
    <rect x="3.5" y="5" width="17" height="15.5" rx="2" />
    <path d="M8 3v4M16 3v4M3.5 10h17" />
  </Svg>
);
export const Users = (p: P) => (
  <Svg {...p}>
    <circle cx="9" cy="8" r="3.5" />
    <path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.6a3.5 3.5 0 0 1 0 6.8M18 14.4a6.5 6.5 0 0 1 3.5 5.6" />
  </Svg>
);
export const Newspaper = (p: P) => (
  <Svg {...p}>
    <path d="M4 5h13v14a1.5 1.5 0 0 0 3 0V9h-3" />
    <path d="M4 5v13.5A1.5 1.5 0 0 0 5.5 20H18.5M8 9h5M8 13h5M8 16.5h3" />
  </Svg>
);
export const Info = (p: P) => (
  <Svg {...p}>
    <circle cx="12" cy="12" r="9" />
    <path d="M12 11v5M12 8h.01" />
  </Svg>
);
export const LogOut = (p: P) => (
  <Svg {...p}>
    <path d="M9 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h3M15 8l4 4-4 4M19 12H9" />
  </Svg>
);
export const HomeIcon = (p: P) => (
  <Svg {...p}>
    <path d="m3.5 11 8.5-7 8.5 7" />
    <path d="M5.5 9.5V20h13V9.5M10 20v-5.5h4V20" />
  </Svg>
);
export const Star = (p: P) => (
  <Svg {...p}>
    <path d="m12 3.5 2.6 5.3 5.9.9-4.3 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.3-4.1 5.9-.9Z" />
  </Svg>
);
export const Briefcase = (p: P) => (
  <Svg {...p}>
    <rect x="3" y="7" width="18" height="13" rx="2" />
    <path d="M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2M3 12.5h18" />
  </Svg>
);
export const Activity = (p: P) => (
  <Svg {...p}>
    <path d="M3 12h4l2.5-6 5 12 2.5-6h4" />
  </Svg>
);
export const Shield = (p: P) => (
  <Svg {...p}>
    <path d="M12 3l7 3v5.5c0 4.4-3 8-7 9.5-4-1.5-7-5.1-7-9.5V6l7-3z" />
  </Svg>
);
export const Rocket = (p: P) => (
  <Svg {...p}>
    <path d="M5 15c-1.5 1-2 4-2 6 2 0 5-.5 6-2M14 4c3-1 5-1 6 0 1 1 1 3 0 6l-6 6-6-6 6-6zM9 14l-3 1-2-2 1-3M14 10a1 1 0 1 0 0-2 1 1 0 0 0 0 2z" />
  </Svg>
);
export const TrendingUp = (p: P) => (
  <Svg {...p}>
    <path d="M3 17l6-6 4 4 8-8M15 7h6v6" />
  </Svg>
);
export const PanelLeft = (p: P) => (
  <Svg {...p}>
    <rect x="3" y="4" width="18" height="16" rx="2" />
    <path d="M9 4v16" />
  </Svg>
);

/**
 * The product mark: three rising bars, the last one in the accent. `inverse` draws it on a light
 * square, for dark backgrounds such as the sidebar.
 */
export function Logo({ className = "h-6 w-6", inverse = false }: { className?: string; inverse?: boolean }) {
  const square = inverse ? "#ffffff" : "var(--ink)";
  const bars = inverse ? "var(--side)" : "var(--page)";
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden>
      <rect x="1" y="1" width="22" height="22" rx="6" fill={square} />
      <rect x="6" y="12.5" width="3" height="5.5" rx="1" fill={bars} opacity="0.55" />
      <rect x="10.5" y="9.5" width="3" height="8.5" rx="1" fill={bars} opacity="0.8" />
      <rect x="15" y="6" width="3" height="12" rx="1" fill="var(--accent)" />
    </svg>
  );
}
