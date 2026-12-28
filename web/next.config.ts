import type { NextConfig } from "next";

const config: NextConfig = {
  images: { unoptimized: true },
  // The data packages (the compressed real one and the sample) are read from disk at runtime.
  outputFileTracingIncludes: {
    "/**": ["./sample-data/**", "./.package/**"],
  },
};

export default config;
