import os from "node:os";
import path from "node:path";
import { defineConfig } from "@playwright/test";

// Starts a fresh backend and a production frontend. Ports 3000 and 8000 must be free.
// Default interpreter: the backend virtual environment (apps/api/.venv). Set PYTHON to override.
const python =
  process.env.PYTHON ?? (process.platform === "win32" ? ".\\.venv\\Scripts\\python.exe" : "./.venv/bin/python");

export default defineConfig({
  testDir: "./e2e",
  workers: 1, // the backend trains one job at a time
  timeout: 60_000,
  expect: { timeout: 20_000 },
  use: { baseURL: "http://localhost:3000", trace: "retain-on-failure" },
  webServer: [
    {
      command: `"${python}" -m uvicorn app.main:app --port 8000`,
      cwd: "../api",
      // Saved experiments from the tests go to a temporary folder, never into the repository.
      env: { SMART_DICE_ARTIFACTS_DIR: path.join(os.tmpdir(), "smart-dice-e2e-artifacts") },
      url: "http://127.0.0.1:8000/api/v1/health",
    },
    { command: "npm run build && npm run start", url: "http://localhost:3000", timeout: 180_000 },
  ],
});
