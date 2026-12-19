import type { NextConfig } from "next";

const config: NextConfig = {
  images: { unoptimized: true },
  // The sample data package is read from disk at runtime.
  outputFileTracingIncludes: {
    "/**": ["./sample-data/**"],
  },
};

export default config;
