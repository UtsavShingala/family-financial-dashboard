// The only module that calls the backend. Everything goes through the /api rewrite.

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    credentials: "same-origin",
    cache: "no-store",
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  // a 401 is thrown like any other error; useApi() turns it into a redirect to /login
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {
      // body was not JSON; keep the status text
    }
    throw new ApiError(res.status, detail);
  }
  return JSON.parse(await res.text(), (_key, v) => (typeof v === "string" ? tidy(v) : v)) as T;
}

// Exchange text arrives as the exchanges wrote it: filing headlines carry HTML character codes
// ("inter&#8208;alia", "&#8377;500 crore") and BSE company names end in a "-$" marker. The
// database keeps what was filed; the cleaning happens here, once, for every page.
const NAMED: Record<string, string> = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " " };

function fromCode(n: number): string {
  // private-use code points are symbol-font glyphs (Wingdings bullets) that show as empty boxes
  const privateUse = (n >= 0xe000 && n <= 0xf8ff) || n >= 0xf0000;
  return n > 0x10ffff || privateUse ? "" : String.fromCodePoint(n);
}

export function tidy(s: string): string {
  if (!s.includes("&") && !s.includes("-$")) return s;
  return s
    .replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi, (whole, code: string) => {
      if (code[0] === "#") return fromCode(code[1].toLowerCase() === "x" ? parseInt(code.slice(2), 16) : parseInt(code.slice(1), 10));
      return NAMED[code.toLowerCase()] ?? whole;
    })
    .replace(/\s*-\$(?=$|[\s,.;:)])/g, "");
}

export function qs(params: Record<string, string | number | boolean | null | undefined>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== null && v !== undefined && v !== "") p.set(k, String(v));
  }
  const s = p.toString();
  return s ? `?${s}` : "";
}
