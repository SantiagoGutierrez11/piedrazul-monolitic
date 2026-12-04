import { defineConfig, devices } from '@playwright/test';

// Requiere el stack arriba (docker compose up -d --build) y los datos de ejemplo.
export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.e2e.ts',
  // Los recorridos comparten la paciente de prueba: se ejecutan en orden y de a uno.
  fullyParallel: false,
  workers: 1,
  timeout: 60_000,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: process.env['E2E_FRONTEND_URL'] ?? 'http://localhost:4200',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
});
