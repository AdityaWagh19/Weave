import { defineConfig } from "@playwright/test";
import { fileURLToPath } from "node:url";

const webDir = fileURLToPath(new URL(".", import.meta.url));
const rootDir = fileURLToPath(new URL("../..", import.meta.url));
const python =
  process.env.WEAVE_PYTHON ??
  fileURLToPath(
    new URL(
      process.platform === "win32" ? "../../.venv/Scripts/python.exe" : "../../.venv/bin/python",
      import.meta.url,
    ),
  );

export default defineConfig({
  testDir: "./e2e",
  timeout: 45_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL ?? "http://127.0.0.1:5173",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    viewport: { width: 1280, height: 900 },
  },
  webServer: [
    {
      command: `"${python}" -m uvicorn weave_api.main:app --host 127.0.0.1 --port 8000`,
      cwd: rootDir,
      url: "http://127.0.0.1:8000/health",
      reuseExistingServer: true,
      timeout: 45_000,
      env: {
        WEAVE_DATABASE_URL: "sqlite:///./artifacts/playwright.db",
        WEAVE_ARTIFACT_ROOT: "./artifacts/playwright-store",
      },
    },
    {
      command: "pnpm dev --host 127.0.0.1 --port 5173",
      cwd: webDir,
      url: "http://127.0.0.1:5173",
      reuseExistingServer: true,
      timeout: 60_000,
    },
  ],
});
