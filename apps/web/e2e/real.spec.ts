// Integration tests: real frontend and real backend, no intercepted requests.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const routes = [["/", "Overview"], ["/playground", "Game Playground"], ["/arena", "Algorithm Arena"], ["/policy", "Policy Explorer"], ["/research", "Historical Research"], ["/about", "About the Research"]];
const button = (page: Page, name: string | RegExp) => page.getByRole("button", { name, exact: typeof name === "string" });
const link = (page: Page, name: string) => page.getByRole("link", { name, exact: true });

async function expectAccessible(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => `${v.id}: ${v.nodes[0].target}`)).toEqual([]);
}

for (const [path, title] of routes) {
  test(`${path} loads directly, has no serious axe violations and fits small screens`, async ({ page }) => {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1, name: title })).toBeVisible();
    await expect(page.getByText("API connected")).toBeVisible();
    await page.waitForTimeout(800); // entrance animations
    await expectAccessible(page);
    for (const width of [320, 768]) {
      await page.setViewportSize({ width, height: 800 });
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBe(0);
    }
  });
}

test("overview and main navigation", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Historical data connected")).toBeVisible();
  await expect(page.getByText("Backend API:")).toContainText("OK");
  await expect(page.getByText("1,350", { exact: true })).toBeVisible();
  for (const name of ["Game Playground", "Algorithm Arena"]) {
    await page.goto("/");
    await link(page, `Open ${name}`).click();
    await expect(page.getByRole("heading", { level: 1, name })).toBeVisible();
  }
  await link(page, "About").click();
  await expect(page.getByRole("table")).toContainText("100 squares");
  await expect(page.getByRole("heading", { level: 2 })).toHaveCount(7);
});

test("playground: keyboard move, hint, reset, new game and invalid action", async ({ page, request }) => {
  const created = page.waitForResponse((r) => r.url().endsWith("/api/v1/games") && r.request().method() === "POST");
  await page.goto("/playground");
  const { game_id } = await (await created).json();
  await button(page, "Show BFS hint").click();
  await button(page, "Play 1").focus();
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("Position")).toHaveText("2");
  await expect(page.getByText("Shortest remaining moves")).toBeVisible();
  await button(page, "Reset").click();
  await expect(page.getByTestId("Position")).toHaveText("1");
  await button(page, "New game").click();
  await expect(page.getByTestId("Your moves")).toHaveText("0");
  const bad = await request.post("http://127.0.0.1:8000/api/v1/games/step", { data: { game_id, action: 7 } });
  expect(bad.status()).toBeGreaterThanOrEqual(400);
  expect(bad.status()).toBeLessThan(500);
  // Win by following the recommendation; every die is then disabled.
  for (let move = 0; move < 3; move++) {
    await expect(button(page, "Reset")).toBeEnabled();
    const die = await page.locator("p:has-text('Recommended:') b").innerText();
    await button(page, `Play ${die}`).click();
  }
  await expect(page.getByText("Finished in 3 moves")).toBeVisible();
  for (let die = 1; die <= 6; die++) await expect(button(page, `Play ${die}`)).toBeDisabled();
});

test("arena to policy explorer: train, compare, stop polling, explore", async ({ page }) => {
  let polls = 0;
  page.on("request", (r) => { if (r.url().includes("/training/jobs/")) polls++; });
  await page.goto("/arena");
  await button(page, "Start training").click();
  await expect(page.getByTestId("run-1")).toContainText("Training completed");
  await page.getByRole("combobox", { name: "Algorithm" }).selectOption("sarsa");
  await button(page, "Start training").click();
  await expect(page.getByTestId("run-2")).toContainText("Training completed");
  await expect(page.getByText("Same board and settings.")).toBeVisible();
  const settled = polls;
  await page.waitForTimeout(2500);
  expect(polls).toBe(settled);

  await expectAccessible(page); // results, charts and comparison
  await page.getByTestId("run-1").getByRole("link", { name: "Explore policy" }).click();
  await expect(page.getByTestId("selected")).toHaveText("Square 1");
  await page.reload();
  await button(page, /^Square 2(,|$)/).click();
  await expect(page.getByTestId("selected")).toHaveText("Square 2");
  await expect(page.getByRole("columnheader", { name: "Q-value" })).toBeVisible();
  await expect(page.getByText("BFS optimal:")).toBeVisible();
  await button(page, /^Follow/).click();
  await expect(page.getByTestId("selected")).not.toHaveText("Square 2");
  await button(page, "Reset").click();
  await button(page, "BFS policy").click();
  for (let i = 0; i < 3; i++) await button(page, /^Follow/).click();
  await expect(page.getByTestId("selected")).toHaveText("Square 30");
  await expectAccessible(page);
  await page.setViewportSize({ width: 320, height: 800 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBe(0);
});

test("arena: validation, live progress and cancel", async ({ page }) => {
  await page.goto("/arena");
  await page.getByLabel("Initial epsilon").fill("0.5");
  await page.getByLabel("Minimum epsilon").fill("0.9");
  await button(page, "Start training").click();
  await expect(page.getByText("epsilon_min cannot exceed epsilon_start")).toBeVisible();
  await page.getByLabel("Initial epsilon").fill("1");
  await page.getByLabel("Minimum epsilon").fill("0.05");
  await page.getByRole("combobox", { name: "Board" }).selectOption("demo-100");
  await page.getByLabel("Training episodes").fill("50000");
  await button(page, "Start training").click();
  const run = page.getByTestId("run-1");
  await expect(run).toContainText("Greedy check");
  await run.getByRole("button", { name: "Cancel" }).click();
  await expect(run).toContainText("cancelled");
});

test("unknown job (the same response as after a backend restart)", async ({ page }) => {
  await page.goto("/policy?job_id=does-not-exist");
  await expect(page.getByText("restarting the backend removes them")).toBeVisible();
});
