export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export interface Board { size: number; snakes: Record<string, number>; ladders: Record<string, number> }
export interface PresetBoard { id: string; source: string; minimum_moves: number | null; board: Board }
export interface GameState { position: number; done: boolean; valid_actions: number[] }
export interface Game { game_id: string; board: Board; state: GameState; solver: { reachable: boolean; minimum_moves: number | null } }
export interface PathStep { from_position: number; dice_value: number; landing_position: number; final_position: number }
export interface Hint { position: number; distance_to_goal: number | null; recommended_actions: number[]; path: PathStep[] }
export interface Move extends Omit<GameState, "position"> {
  previous_position: number; dice_value: number; landing_position: number; final_position: number;
  transition_type: "normal" | "snake" | "ladder"; reward: number;
}

export type Algorithm = "q_learning" | "sarsa" | "expected_sarsa";
export interface TrainingSettings { alpha: number; gamma: number; epsilon_start: number; epsilon_min: number; epsilon_decay: number; episodes: number; max_steps: number; eval_episodes: number; seed: number }
export interface Metrics { episodes: number; success_rate: number; truncated_rate: number; mean_moves: number | null; mean_reward: number; optimality_gap: number | null }
export interface Job {
  job_id: string; status: "queued" | "running" | "completed" | "failed" | "cancelled"; episode: number; total_episodes: number; elapsed_seconds: number; error: string | null;
  metrics: { successful: number; truncated: number; window: number; recent_mean_reward: number; recent_success_rate: number; latest_checkpoint: (Metrics & { episode: number }) | null } | null;
}
export type PolicyKey = "agent" | "random" | "always_roll_6" | "bfs_oracle";
export interface PolicyBench extends Metrics { label: string; per_seed: { seed: number; success_rate: number; mean_moves: number | null }[] }
export interface Benchmark {
  eval_seeds: number[]; eval_episodes_per_seed: number; max_steps: number; minimum_moves: number;
  policies: Record<PolicyKey, PolicyBench>; policy_agreement: number;
}
export type Verdict = "stable_optimal_play" | "optimal_at_final_checkpoint_only" | "optimal_then_regressed" | "never_optimal";
export interface ConvergenceAssessment {
  first_optimal_episode: number | null; checkpoint_spacing: number | null; final_checkpoint_optimal: boolean;
  regressions_after_first_optimal: number; stable_from_episode: number | null; stable_checkpoints_required: number; verdict: Verdict; note: string;
}
export interface SavedExperiment {
  experiment_id: string; created_at: string; algorithm: Algorithm; board_id: string; board_size: number; episodes: number; seed: number;
  alpha: number; gamma: number; success_rate: number; mean_moves: number | null; optimality_gap: number | null; policy_agreement: number;
  verdict: Verdict; duration_seconds: number | null;
}
export interface RolloutStep {
  step: number; from: number; die: number; greedy: number[]; q: Record<string, number>; untried: number[]; bfs_optimal: number[] | null;
  is_optimal: boolean | null; landing: number; final: number; transition: Move["transition_type"]; reward: number;
}
export interface Rollout {
  algorithm: Algorithm; board_id: string; seed: number; board: Board; minimum_moves: number; finished: boolean; truncated: boolean;
  moves: number; total_reward: number; steps: RolloutStep[];
}
export interface TrainingResult {
  algorithm: Algorithm; board_id: string; board: Board; config: TrainingSettings; exploratory: boolean; minimum_moves: number; duration_seconds: number;
  benchmark: Benchmark; convergence: ConvergenceAssessment; experiment_id: string | null;
  training: Metrics & { successful_episodes: number; truncated_episodes: number; reward_history: number[] };
  evaluation: Metrics; checkpoints: (Metrics & { episode: number })[]; policy_agreement: number; convergence_episode: number | null;
}

export type Status = "agree" | "disagree" | "ambiguous";
export interface PolicyState {
  state: number; distance: number; status: Status; reason: "unvisited" | "untried" | "mixed_tie" | null; greedy: number[]; optimal: number[];
  actions: { die: number; q: number; tried: boolean; landing: number; final: number; transition: Move["transition_type"] }[];
}
export interface PolicyReport {
  job_id: string; algorithm: Algorithm; board_id: string; board: Board; minimum_moves: number; policy_agreement: number; exploratory: boolean;
  episodes: number; seed: number; states: PolicyState[];
}

async function request<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(8000),
  }).catch(() => { throw new Error(`Cannot reach the API at ${API_URL}. Check that the backend is running.`); });
  if (!response.ok) {
    const detail = (await response.json().catch(() => null))?.detail;
    throw new Error(typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map((d) => `${d.loc?.at(-1) === "body" ? "" : `${d.loc?.at(-1)}: `}${d.msg.replace("Value error, ", "")}`).join("; ") : `Request failed (${response.status}).`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  submit: (body: TrainingSettings & { board_id: string; algorithm: Algorithm }) => request<Job>("/api/v1/training/jobs", "POST", body),
  job: (id: string) => request<Job>(`/api/v1/training/jobs/${id}`),
  result: (id: string) => request<TrainingResult>(`/api/v1/training/jobs/${id}/result`),
  cancel: (id: string) => request<Job>(`/api/v1/training/jobs/${id}/cancel`, "POST"),
  policy: (id: string) => request<PolicyReport>(`/api/v1/training/jobs/${encodeURIComponent(id)}/policy`),
  save: (job_id: string) => request<{ experiment_id: string }>("/api/v1/experiments", "POST", { job_id }),
  experiments: () => request<{ experiments: SavedExperiment[] }>("/api/v1/experiments"),
  loadExperiment: (id: string) => request<{ experiment_id: string; job: Job }>(`/api/v1/experiments/${encodeURIComponent(id)}/load`, "POST"),
  rolloutJob: (id: string, seed: number) => request<Rollout>(`/api/v1/training/jobs/${encodeURIComponent(id)}/rollout?seed=${seed}`),
  rolloutExperiment: (id: string, seed: number) => request<Rollout>(`/api/v1/experiments/${encodeURIComponent(id)}/rollout?seed=${seed}`),
  health: () => request<{ status: string }>("/api/v1/health"),
  boards: () => request<PresetBoard[]>("/api/v1/boards"),
  create: (board: Board) => request<Game>("/api/v1/games", "POST", { board }),
  step: (game_id: string, action: number) => request<Move>("/api/v1/games/step", "POST", { game_id, action }),
  hint: (id: string) => request<Hint>(`/api/v1/games/${id}/hint`),
  reset: (id: string) => request<GameState>(`/api/v1/games/${id}/reset`, "POST"),
  remove: (id: string) => request<unknown>(`/api/v1/games/${id}`, "DELETE"),
};

// ---- Historical research API (read-only). Never mix with the Arena types above.
export type RAlgorithm = "Q-Learning" | "SARSA" | "Expected SARSA";
export interface RStat { mean: number | null; sd_boards: number | null; min: number | null; max: number | null; n_boards: number }
export interface ROverview {
  schema_version: string; boards: number; runs: number; algorithms: number; learning_rates: number; checkpoints: number; training_episodes: number;
  final_optimality: { optimal_runs: number; total_runs: number; board_configurations_all_replicates_optimal: number; total_board_configurations: number };
  m2_mean_over_runs: number; m2_by_board_size: Record<string, number>;
  convergence: { never_optimal_runs: number; runs_regressing_after_first_optimal: number };
  provenance: { source_sha256: string; notebook_sha256: string | null; exported_at: string; algorithm_audit: string };
}
export interface RRun {
  run_id: number; board_id: string; n: number; board_seed: number; algorithm: RAlgorithm; alpha: number; replicate: number; final_success_rate: number;
  final_gap_moves: number | null; m1: number; m2: number; m3: number; first_optimal_frac: number | null; first_optimal_frac_censored: number;
  censored: boolean; n_regressions: number; optimal_at_first_checkpoint: boolean; optimal_at_final_checkpoint: boolean;
}
export type RValues = Record<string, number | string | boolean | null>;
export interface RRunDetail { run: RRun; configuration: RValues; final_metrics: RValues }
export interface RCheckpoint { episode: number; success_rate: number; mean_moves: number | null; mean_return: number | null; gap_moves: number | null; gap_pct: number | null }
export interface RCell { n: number; algorithm: RAlgorithm; alpha: number; m1: RStat; m2: RStat; m3: RStat; speed: RStat; stability: RStat; runs: number; censored_runs: number }
export interface RMetrics { definitions: Record<string, string>; cells: RCell[] }
export interface RSummaryPoint { n: number; algorithm: RAlgorithm; alpha: number; episode: number; mean_gap: number | null; n_valid_boards: number; total_boards: number; mean_success: number; ci95: number | null }
export interface RBoardPoint { board_seed: number; episode: number; gap_moves: number | null; success_rate: number; n_replicates: number }
export interface RTrainingPoint { n: number; algorithm: RAlgorithm; alpha: number; episode: number; mean: number; n_runs: number }
export interface RBoard { board_id: string; n: number; sha256: string; hash_verified: boolean; snakes: [number, number][]; ladders: [number, number][] }
export interface RPolicy {
  run: RRun; board_id: string; board_sha256: string; q_table: (number | null)[][]; m1: number; m2: number; m3: number; n_evaluated_states: number; n_greedy_actions: number;
  states: { state: number; status: "evaluated" | "jump_start" | "unreachable" | "dead_end"; legal_actions: number[]; greedy_actions: number[] | null; optimal_actions: number[] | null }[];
}
export const research = <T,>(path: string) => request<T>(`/api/v1/research${path}`);
