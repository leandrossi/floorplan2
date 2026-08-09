import type { NextConfig } from "next";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";

const appDir = dirname(fileURLToPath(import.meta.url));
const apiUpstreamHost = process.env.API_UPSTREAM_HOST?.trim();
const apiUpstreamProtocol = process.env.API_UPSTREAM_PROTOCOL === "http" ? "http" : "https";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  turbopack: {
    root: appDir,
  },
  async rewrites() {
    if (!apiUpstreamHost) return [];
    return [
      {
        source: "/api/health",
        destination: `${apiUpstreamProtocol}://${apiUpstreamHost}/health`,
      },
      {
        source: "/api/:path*",
        destination: `${apiUpstreamProtocol}://${apiUpstreamHost}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
