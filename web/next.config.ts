import type { NextConfig } from "next";

// The browser only ever talks to this Next.js origin. /api/* is forwarded to the FastAPI process,
// so the login cookie is same-origin and one Cloudflare Tunnel hostname serves everything.
// 8210 / 3210: ports 8000 and 3000 belong to another project on this PC (see `serve` in cli.py)
const API_URL = process.env.API_URL ?? "http://127.0.0.1:8210";

const nextConfig: NextConfig = {
  // "Today" and "Worth a look" became one Filings page; old links and bookmarks still land right
  async redirects() {
    return [{ source: "/week", destination: "/filings?range=7", permanent: false }];
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API_URL}/api/:path*` }];
  },
};

export default nextConfig;
