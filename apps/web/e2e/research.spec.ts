// Dashboard tests: real backend. Expected values are fetched from the research API, never typed in.
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

const API = "http://127.0.0.1:8000/api/v1/research";
const get = async (request: APIRequestContext, path: string) => (await request.get(API + path)).json();
const num = (v: number | null, digits = 3) => (v === null ? "undefined" : String(Math.round(v * 10 ** digits) / 10 ** digits));
const section = (page: Page, id: string) => page.locator(`#${id}`);

test.beforeEach(async ({ page }) => {
  page.on("pageerror", (e) => { throw e; });
});

test("overview shows API values with exact labels and no Arena requests", async ({ page, request }) => {
  const calls: string[] = [];
  page.on("request", (r) => calls.push(r.url()));
  await page.goto("/research");
  const o = await get(request, "/overview");
  await expect(page.getByTestId("Boards")).toHaveText(String(o.boards));
  await expect(page.getByTestId("Training runs")).toHaveText(String(o.runs));
  await expect(page.getByTestId("Training episodes")).toHaveText(o.training_episodes.toLocaleString("en-US"));
  await expect(page.getByTestId("Optimal at the final checkpoint")).toHaveText(`${o.final_optimality.optimal_runs} / ${o.final_optimality.total_runs}`);
  const label = "All five replicates optimal at the final checkpoint";
  await expect(page.getByTestId(label)).toHaveText(`${o.final_optimality.board_configurations_all_replicates_optimal} / ${o.final_optimality.total_board_configurations}`);
  await expect(page.getByTestId("M2, primary metric")).toHaveText(num(o.m2_mean_over_runs, 4));
  await expect(section(page, "overview").locator("dt", { hasText: /convergence/i })).toHaveCount(0);
  await expect(page.getByText("have not yet been independently audited")).toBeVisible();
  await page.getByText("What is M2?").click();
  await expect(page.getByText("strict agreement")).toBeVisible();
  expect(calls.filter((u) => u.includes("/training/") || u.includes("/games"))).toEqual([]);
});

test("configuration comes from stored run settings", async ({ page, request }) => {
  await page.goto("/research");
  for (const n of [30, 100]) {
    const first = (await get(request, `/runs?n=${n}&page_size=1`)).items[0].run_id;
    const config = (await get(request, `/runs/${first}`)).configuration;
    const row = section(page, "design").locator(`tbody tr:has(td:first-child:text-is("${n}"))`);
    await expect(row).toContainText(String(config.n_episodes));
    await expect(row).toContainText(String(config.decay_rate));
  }
  for (const text of ["Q-Learning", "SARSA", "Expected SARSA", "Board sizes: 30, 50, 100", "Learning rates: 0.1, 0.3, 0.5", "Replicates per board and configuration: 5"])
    await expect(section(page, "design")).toContainText(text);
});

test("performance filters, primary metric and censoring", async ({ page, request }) => {
  await page.goto("/research");
  const all = section(page, "performance");
  await expect(all.locator("tbody tr")).toHaveCount(27);
  await all.getByLabel("Board size").selectOption("100");
  await all.getByLabel("Algorithm").selectOption("SARSA");
  await all.getByLabel("Learning rate").selectOption("0.5");
  await expect(all.locator("tbody tr")).toHaveCount(1);
  const cell = (await get(request, "/metrics?n=100&algorithm=SARSA&alpha=0.5")).cells[0];
  const row = all.locator("tbody tr");
  await expect(row).toContainText(`${num(cell.m2.mean)} ± ${num(cell.m2.sd_boards)}`);
  await expect(row).toContainText(`${num(cell.m1.mean)} ± ${num(cell.m1.sd_boards)}`);
  await expect(row).toContainText(`${num(cell.m3.mean)} ± ${num(cell.m3.sd_boards)}`);
  await expect(row).toContainText(`${cell.censored_runs} of ${cell.runs}`);
  await expect(all.getByRole("columnheader", { name: /M2 \(primary\)/ })).toBeVisible();
});

test("curves: every view renders and undefined values are explained", async ({ page, request }) => {
  const summary = (await get(request, "/curves?n=30")).points;
  expect(summary.some((p: { n_valid_boards: number; total_boards: number }) => p.n_valid_boards < p.total_boards)).toBe(true);
  await page.goto("/research");
  const curves = section(page, "curves");
  await expect(curves.getByTestId("curve-chart").locator(".recharts-line")).toHaveCount(3);
  await curves.getByLabel("Compare").selectOption("alpha");
  await expect(curves.getByTestId("curve-chart")).toHaveAttribute("aria-label", /α = 0.1, α = 0.3, α = 0.5/);
  await curves.getByLabel("Curve").selectOption("training");
  await expect(curves).toContainText("includes exploration");
  await expect(curves.getByTestId("curve-chart").locator(".recharts-line")).toHaveCount(3);
  await curves.getByLabel("Curve").selectOption("boards");
  await expect(curves.getByTestId("curve-chart").locator(".recharts-line")).toHaveCount(10);
  await expect(curves.getByTestId("undefined-count")).toContainText("are undefined and left as gaps, not zeros");
  await curves.getByLabel("Curve").selectOption("success");
  await expect(curves.getByTestId("curve-chart")).toBeVisible();
});

test("run explorer: filters, sorting and pagination match the API", async ({ page, request }) => {
  await page.goto("/research");
  const runs = section(page, "runs");
  const first = () => runs.getByTestId("run-row").first().locator("td").first();
  await runs.getByLabel("Algorithm").selectOption("SARSA");
  await runs.getByLabel("Board size").selectOption("50");
  const q = "algorithm=SARSA&n=50&page_size=15";
  const page1 = await get(request, `/runs?${q}`);
  await expect(runs.getByTestId("run-total")).toContainText(`${page1.total} runs, page 1`);
  await expect(first()).toHaveText(String(page1.items[0].run_id));
  await runs.getByRole("button", { name: "Next" }).click();
  await expect(first()).toHaveText(String((await get(request, `/runs?${q}&page=2`)).items[0].run_id));
  await runs.getByLabel("Sort by").selectOption("m2");
  await runs.getByLabel("Order").selectOption("desc");
  await expect(runs.getByTestId("run-total")).toContainText("page 1");
  await expect(first()).toHaveText(String((await get(request, `/runs?${q}&sort=m2&order=desc`)).items[0].run_id));
  await runs.getByLabel("Censored (never optimal)").selectOption("true");
  await expect(runs.getByTestId("run-total")).toContainText("0 runs, page 1 of 1. No run matches");
  await runs.getByLabel("Board size").selectOption("100");
  await expect(runs.getByTestId("run-total")).toContainText("1 runs");
  await expect(runs.getByTestId("run-row")).toContainText("censored (never optimal)");
});

test("selecting a run loads its checkpoints and the matching board policy", async ({ page, request }) => {
  const censored = (await get(request, "/runs?censored=true")).items[0];
  await page.goto("/research");
  const runs = section(page, "runs");
  await runs.getByLabel("Open run ID").fill(String(censored.run_id));
  await runs.getByRole("button", { name: "Open", exact: true }).click();
  await expect(runs.getByTestId("checkpoint-row")).toHaveCount(10);
  await expect(runs.getByTestId("run-detail")).toContainText("Never reached an optimal checkpoint (censored)");
  const policy = await get(request, `/runs/${censored.run_id}/policy`);
  const panel = section(page, "policy");
  await expect(panel.getByRole("heading", { level: 2 })).toHaveText(`Policy inspection: run ${censored.run_id}`);
  await expect(panel.getByTestId("hash-status")).toContainText("Board hash verified");
  await expect(panel.getByTestId("hash-status")).toContainText(policy.board_id);
  await expect(panel.getByTestId("policy-M2")).toHaveText(num(policy.m2, 4));
  await expect(panel.getByTestId("policy-M1")).toHaveText(num(policy.m1, 4));
  await expect(panel).toContainText(`${policy.n_evaluated_states} eligible states`);
  await panel.getByRole("button", { name: /^Square 1(,|$)/ }).click();
  const legal = policy.states[0].legal_actions.length;
  await expect(panel.getByTestId("policy-square")).toHaveText("Square 1");
  await expect(panel.locator("tbody tr")).toHaveCount(legal);
  await expect(panel.locator("tbody tr").first()).toContainText(num(policy.q_table[1][0]));
  // switching run replaces the policy; it never shows the previous run's board
  const other = (await get(request, "/runs?n=30&page_size=1")).items[0].run_id;
  await runs.getByLabel("Open run ID").fill(String(other));
  await runs.getByRole("button", { name: "Open", exact: true }).click();
  await expect(panel.getByRole("heading", { level: 2 })).toHaveText(`Policy inspection: run ${other}`);
  await expect(panel.getByTestId("hash-status")).toContainText("n30_s");
});

test("unknown run id is reported", async ({ page }) => {
  await page.goto("/research");
  const runs = section(page, "runs");
  await runs.getByLabel("Open run ID").fill("999999");
  await runs.getByRole("button", { name: "Open", exact: true }).click();
  await expect(runs.getByRole("alert")).toContainText("was not found");
});
