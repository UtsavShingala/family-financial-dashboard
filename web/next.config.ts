import type { NextConfig } from "next";

// The browser only ever talks to this Next.js origin. /api/* is forwarded to the FastAPI process,
// so the login cookie is same-origin and one Cloudflare Tunnel hostname serves everything.
const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API_URL}/api/:path*` }];
  },
};

export default nextConfig;
