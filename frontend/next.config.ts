import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  eslint: {
    ignoreDuringBuilds: true,
  },
  images: {
    unoptimized: true,
  },
  async rewrites() {
    const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL;
    if (!backendUrl && process.env.VERCEL) {
      return [];
    }
    const target = backendUrl || "http://localhost:8000";
    return [
      {
        source: "/api/:path*",
        destination: `${target}/api/:path*`,
      },
      {
        source: "/health",
        destination: `${target}/health`,
      },
      {
        source: "/docs",
        destination: `${target}/docs`,
      },
      {
        source: "/openapi.json",
        destination: `${target}/openapi.json`,
      },
    ];
  },
};

export default nextConfig;
