import type { NextConfig } from "next";

const config: NextConfig = {
  poweredByHeader: false,
  ...(process.env.APP_RUNTIME === "compose"
    ? { allowedDevOrigins: ["web"] }
    : {}),
};

export default config;
