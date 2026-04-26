import type { NextConfig } from "next";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";

const BACKEND_URL = process.env.BACKEND_URL || "http://localhost:8000";
const TURBOPACK_ROOT = dirname(fileURLToPath(import.meta.url));

const nextConfig: NextConfig = {
  reactCompiler: true,
  httpAgentOptions: {
    keepAlive: true,
  },
  turbopack: {
    root: TURBOPACK_ROOT,
  },
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${BACKEND_URL}/api/:path*`,
      },
      {
        source: "/health",
        destination: `${BACKEND_URL}/health`,
      },
      {
        source: "/auth/:path*",
        destination: `${BACKEND_URL}/auth/:path*`,
      },
    ];
  },
  serverExternalPackages: [],
};

export default nextConfig;
