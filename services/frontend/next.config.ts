import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: 'standalone',
  typescript: {
    // ✅ TypeScript validation ENABLED - 0 errores, seguridad de tipos garantizada
    ignoreBuildErrors: false,
  },
  // Note: Next.js 16 removed eslint config option - use next lint instead
};

export default nextConfig;
