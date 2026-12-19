import type { NextConfig } from "next";

const config: NextConfig = {
  images: { unoptimized: true },
  // The data packages (committed real one and sample) are read from disk at runtime.
  outputFileTracingIncludes: {
    "/**": ["./sample-data/**", "./data/package/**"],
  },
};

export default config;
