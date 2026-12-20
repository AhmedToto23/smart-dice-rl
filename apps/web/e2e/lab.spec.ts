// Real training workflow: real frontend, real backend, no intercepted requests.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const API = "http://127.0.0.1:8000/api/v1";
const button = (page: Page, name: string | RegExp) => page.getByRole("button", { name, exact: typeof name === "string" });

async function expectAccessible(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => `${v.id}: ${v.nodes[0].target}`)).toEqual([]);
}

test("train, compare with BFS and baselines, save, reload without retraining, watch the agent", async ({ page }) => {
  await page.goto("/arena");
  await button(page, "Start training").click();
  await expect(page.getByTestId("run-1")).toContainText("Training completed");

  // Evaluation against BFS and baselines, and an honest convergence statement.
  for (const key of ["agent", "random", "always_roll_6", "bfs_oracle"]) await expect(page.getByTestId(`policy-${key}`)).toBeVisible();
  await expect(page.getByTestId("policy-bfs_oracle")).toContainText("100%");
  await expect(page.getByTestId("convergence")).toContainText("not proof that the Q-table has converged");
  await expect(page.getByText("separate seeds", { exact: false }).first()).toBeVisible();
  await expectAccessible(page);

  // Save, then reload the page (this clears the in-memory runs) and load from disk.
  await button(page, "Save experiment").click();
  await expect(page.getByRole("status").filter({ hasText: /Saved as demo-30-q-learning-seed0-ep2000/ })).toBeVisible();
  await expect(button(page, "Saved")).toBeDisabled();
  await page.reload();
  await expect(page.getByTestId("run-1")).toHaveCount(0);
  const row = page.getByTestId("saved-row").filter({ hasText: "demo-30-q-learning-seed0-ep2000" }).first();
  await expect(row).toBeVisible();
  await row.getByRole("button", { name: /^Load / }).click();
  await expect(page.getByText(/No retraining was needed/)).toBeVisible();
  await expect(page.getByTestId("run-1")).toContainText("Training completed");
  await expect(page.getByTestId("policy-agent")).toContainText("100%");
  await expectAccessible(page);

  // The loaded agent plays with its learned policy in the Playground.
  await page.getByRole("link", { name: "Watch agent play" }).click();
  const replay = page.getByTestId("replay");
  await expect(replay.getByRole("combobox", { name: "Agent" })).toContainText("Current Arena run");
  await button(page, "Load agent").click();
  await expect(replay.getByTestId("token")).toHaveAttribute("data-square", "1");
  await button(page, "Step").click();
  await expect(replay.getByRole("columnheader", { name: "Q-value" })).toBeVisible();
  await expect(replay.getByTestId("replay-step")).toContainText("chosen");
  await button(page, "Step").click();
  await button(page, "Step").click();
  await expect(replay.getByTestId("replay-status")).toContainText("Reached the goal in 3 moves (BFS minimum 3)");
  await expect(replay.getByTestId("token")).toHaveAttribute("data-square", "30");
  await expect(button(page, "Step")).toBeDisabled();
  await expectAccessible(page);
});

test("a saved agent can be replayed from the Playground without the Arena", async ({ page, request }) => {
  const created = await request.post(`${API}/training/jobs`, { data: { board_id: "demo-50", algorithm: "expected_sarsa", episodes: 4000, seed: 1, epsilon_decay: 0.998 } });
  expect(created.status()).toBe(202);
  const jobId = (await created.json()).job_id;
  await expect.poll(async () => (await (await request.get(`${API}/training/jobs/${jobId}`)).json()).status, { timeout: 40_000 }).toBe("completed");
  const saved = await request.post(`${API}/experiments`, { data: { job_id: jobId } });
  expect(saved.status()).toBe(201);
  const experimentId = (await saved.json()).experiment_id;

  await page.goto("/playground");
  const replay = page.getByTestId("replay");
  await replay.getByRole("combobox", { name: "Agent" }).selectOption(`exp:${experimentId}`);
  await button(page, "Load agent").click();
  await button(page, "Play").click();
  await expect(replay.getByTestId("replay-status")).toContainText(/Reached the goal in \d+ moves \(BFS minimum 4\)/, { timeout: 15_000 });
  await expect(replay.getByTestId("token")).toHaveAttribute("data-square", "50");
});
