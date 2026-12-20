// Failure states only. These intercept requests; they are not integration tests.
import { expect, test } from "@playwright/test";

for (const path of ["/playground", "/arena", "/about"]) {
  test(`${path} reports an unreachable backend`, async ({ page }) => {
    await page.route("**/api/v1/**", (route) => route.abort());
    await page.goto(path);
    await expect(page.getByText(/could not be reached|Cannot reach/).first()).toBeVisible();
  });
}

test("arena shows a failed job", async ({ page }) => {
  const job = { job_id: "x", status: "failed", episode: 0, total_episodes: 2000, elapsed_seconds: 0, metrics: null, error: "Training failed because of an internal error." };
  await page.route("**/api/v1/training/jobs", (route) => route.fulfill({ status: 202, json: job, headers: { "access-control-allow-origin": "*" } }));
  await page.goto("/arena");
  await page.getByRole("button", { name: "Start training" }).click();
  await expect(page.getByTestId("run-1")).toContainText("internal error");
});

test("research dashboard reports an unavailable dataset", async ({ page }) => {
  const body = { detail: "Historical research data is not available on the server." };
  await page.route("**/api/v1/research/overview", (route) => route.fulfill({ status: 503, json: body, headers: { "access-control-allow-origin": "*" } }));
  await page.goto("/research");
  await expect(page.locator("#overview").getByRole("alert")).toContainText("not available on the server");
});

test("research dashboard shows an empty state without inventing rows", async ({ page }) => {
  await page.route("**/api/v1/research/metrics?**", (route) => route.fulfill({ json: { definitions: {}, cells: [] }, headers: { "access-control-allow-origin": "*" } }));
  await page.goto("/research");
  await page.locator("#performance").getByLabel("Board size").selectOption("30");
  await expect(page.locator("#performance")).toContainText("No configuration matches these filters.");
  await expect(page.locator("#performance tbody tr")).toHaveCount(0);
});

test("overview does not claim a healthy backend or dataset when the API is unreachable", async ({ page }) => {
  await page.route("**/api/v1/**", (route) => route.abort());
  await page.goto("/");
  await expect(page.getByText("Historical data unavailable")).toBeVisible();
  await expect(page.getByText("Backend API:")).toContainText("Unavailable");
  await expect(page.getByText("Historical data connected")).toHaveCount(0);
});
