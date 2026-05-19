import { NextResponse } from 'next/server';

export async function GET() {
  // Validaciones básicas de salud
  const healthCheck = {
    status: 'ok',
    timestamp: new Date().toISOString(),
    uptime: process.uptime(),
    environment: process.env.NODE_ENV,
    version: process.env.npm_package_version || '0.1.0',
    service: 'ai-factory-frontend',
  };

  return NextResponse.json(healthCheck, { status: 200 });
}

// Deshabilitar cache para health checks
export const dynamic = 'force-dynamic';
