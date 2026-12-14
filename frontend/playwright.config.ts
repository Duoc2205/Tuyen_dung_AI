import { defineConfig, devices } from "@playwright/test"

// Kiểm thử giao diện end-to-end. Cần backend chạy ở :8000 và CSDL (docker compose up -d db).
// Chạy: npx playwright test   (tự bật vite :5173 nếu chưa chạy)
export default defineConfig({
  testDir: "./e2e",
  timeout: 120_000,
  fullyParallel: false,
  reporter: [["list"], ["html", { outputFolder: "../reports/e2e", open: "never" }]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:5173",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    locale: "vi-VN",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: process.env.E2E_BASE_URL
    ? undefined
    : { command: "npm run dev", url: "http://localhost:5173", reuseExistingServer: true, timeout: 60_000 },
})
