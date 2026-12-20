import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.research_service as service
from app.main import app

client = TestClient(app)
URL = "/api/v1/research"


def get(path, status=200, **params):
    response = client.get(URL + path, params=params)
    assert response.status_code == status, response.text
    return response.json()


@pytest.fixture(scope="module")
def data():
    return service.snapshot()


def hashes():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in service.RESEARCH_DATA.iterdir()}


def test_overview():
    o = get("/overview")
    assert [o[k] for k in ("boards", "runs", "algorithms", "learning_rates", "checkpoints", "training_episodes")] == [
        30, 1350, 3, 3, 13500, 4050000]
    assert o["final_success"] == {"runs_with_full_success": 1350, "mean_success_rate": 1}
    assert o["final_optimality"]["optimal_runs"] == 1331
    assert o["final_optimality"]["board_configurations_all_replicates_optimal"] == 259
    assert o["convergence"]["never_optimal_runs"] == 1
    assert type(o["convergence"]["never_optimal_runs"]) is int and type(o["final_success"]["runs_with_full_success"]) is int
    assert o["convergence"]["runs_regressing_after_first_optimal"] == 119
    assert o["primary_metric"] == "m2" and o["schema_version"] == "1.0.0"


def test_pagination_and_sorting(data):
    pages = [get("/runs", page=p, page_size=200, sort="m2", order="desc") for p in range(1, 8)]
    items = [r for page in pages for r in page["items"]]
    assert pages[0]["total"] == 1350 and len({r["run_id"] for r in items}) == 1350
    assert [(-r["m2"], r["run_id"]) for r in items] == sorted((-r["m2"], r["run_id"]) for r in items)
    assert get("/runs", page=8, page_size=200)["items"] == []
    for bad in ({"page": 0}, {"page_size": 201}, {"sort": "nope"}, {"n": 40}, {"algorithm": "q_learning"}):
        get("/runs", 422, **bad)


@pytest.mark.parametrize("params,column,expected", [
    ({"n": 50}, "n", 50), ({"board_seed": 103}, "board_seed", 103), ({"algorithm": "SARSA"}, "algorithm", "SARSA"),
    ({"alpha": 0.3}, "alpha", 0.3), ({"replicate": 2}, "replicate", 2),
    ({"final_optimal": False}, "optimal_at_final_checkpoint", False), ({"censored": True}, "censored", True),
    ({"regressed": True}, "n_regressions", None),
])
def test_every_filter(data, params, column, expected):
    body = get("/runs", page_size=200, **params)
    if expected is None:
        assert body["total"] == int((data.table.n_regressions > 0).sum())
        assert all(r["n_regressions"] > 0 for r in body["items"])
    else:
        assert body["total"] == int((data.table[column] == expected).sum()) > 0
        assert all(r[column] == expected for r in body["items"])


def test_run_detail_matches_source_and_unknown_ids(data):
    run_id = int(data.runs.run_id.iloc[10])
    body, row = get(f"/runs/{run_id}"), data.runs.iloc[10]
    assert body["configuration"]["agent_seed"] == row.agent_seed
    assert body["configuration"]["max_steps"] is None
    assert body["final_metrics"]["oracle_mean_optimal_choice_prob"] == row.oracle_mean_optimal_choice_prob
    assert len(get(f"/runs/{run_id}/checkpoints")) == 10
    for suffix in ("", "/policy", "/checkpoints"):
        get(f"/runs/999999999{suffix}", 404)
        get(f"/runs/abc{suffix}", 422)


def test_boards_and_hashes(data):
    boards = get("/boards")
    assert len(boards) == 30 and {b["runs"] for b in boards} == {45}
    for meta in boards:
        board = get(f"/boards/{meta['board_id']}")
        assert board["sha256"] == data.manifest["board_sha256"][meta["board_id"]] and board["hash_verified"]
        assert board["snakes"] == data.boards[meta["board_id"]]["snakes"]
    get("/boards/n30_s999", 404)


def test_policy_mapping_and_metrics_for_all_boards(data):
    for run_id in data.table.groupby("board_id").run_id.first():
        body = get(f"/runs/{run_id}/policy")
        stored = data.runs.set_index("run_id").loc[run_id]
        assert body["board_id"] == stored.board_id and len(body["q_table"]) == stored.n + 1
        assert body["board_sha256"] == data.manifest["board_sha256"][stored.board_id]
        scored = [(len(s["greedy_actions"]), len(set(s["greedy_actions"]) & set(s["optimal_actions"])))
                  for s in body["states"] if s["status"] == "evaluated"]
        k = len(scored)
        assert k == body["n_evaluated_states"] and sum(g for g, _ in scored) == body["n_greedy_actions"]
        assert body["m1"] == pytest.approx(sum(g == h for g, h in scored) / k, abs=1e-12)
        assert body["m2"] == pytest.approx(stored.oracle_mean_optimal_choice_prob, abs=1e-12)
        assert body["m2"] == pytest.approx(sum(h / g for g, h in scored) / k, abs=1e-12)
        assert body["m3"] == pytest.approx(sum(h for _, h in scored) / body["n_greedy_actions"], abs=1e-12)
        q = data.q_tables[run_id]
        assert all(v is None if x != x else v == x for row, raw in zip(body["q_table"], q) for v, x in zip(row, raw))


def test_metric_cells_match_original_exports(data):
    import pandas as pd

    cells = get("/metrics")["cells"]
    assert len(cells) == 27 and sum(c["runs"] for c in cells) == 1350
    for name, table in (("m2", "primary"), ("speed", "speed"), ("stability", "stability")):
        ref = pd.read_csv(service.RESEARCH_DIR / "reference" / f"final_analysis_{table}_by_cell.csv",
                          float_precision="round_trip").set_index(["n", "algorithm", "alpha"])
        for c in cells:
            row = ref.loc[(c["n"], c["algorithm"], c["alpha"])]
            for key in ("mean", "sd_boards", "min", "max", "n_boards"):
                assert c[name][key] == pytest.approx(row[key], abs=1e-12)


def test_metric_filtering():
    body = get("/metrics", n=100, algorithm="SARSA", alpha=0.5)
    assert len(body["cells"]) == 1 and body["cells"][0]["censored_runs"] == 1
    assert body["primary_metric"] == "m2" and body["definitions"]["m2"].startswith("PRIMARY")
    assert get("/metrics", alpha=0.2)["cells"] == []


def test_curves(data):
    points = get("/curves")["points"]
    assert len(points) == 270
    first = get("/curves", n=30, algorithm="Expected SARSA", alpha=0.1)["points"][0]
    assert (first["mean_gap"], first["n_valid_boards"], first["total_boards"]) == (pytest.approx(5.2), 3, 10)
    board = get("/curves/boards", n=30, algorithm="Expected SARSA", alpha=0.1, board_seed=100)["points"]
    assert len(board) == 10 and board[0]["gap_moves"] is None and board[0]["success_rate"] == pytest.approx(0.8)
    training = get("/curves/training", n=50)
    assert len(training["points"]) == 9 * 25 and {p["n_runs"] for p in training["points"]} == {50}
    assert "exploration" in training["note"]
    get("/curves/boards", 422)


def test_read_only():
    before = hashes()
    for path in ("/overview", "/runs", "/boards", "/metrics", "/curves"):
        get(path)
        for method in (client.post, client.put, client.delete):
            assert method(URL + path).status_code == 405
    assert hashes() == before


@pytest.mark.parametrize("damage,message", [("remove", "not available"), ("corrupt", "integrity")])
def test_missing_or_corrupt_data(tmp_path, monkeypatch, damage, message):
    copy = tmp_path / "v1"
    shutil.copytree(service.RESEARCH_DATA, copy)
    if damage == "remove":
        (copy / "manifest.json").unlink()
    else:
        with open(copy / "q_tables.npz", "ab") as handle:
            handle.write(b"x")
    monkeypatch.setattr(service, "RESEARCH_DATA", copy)
    service.reset_cache()
    try:
        detail = get("/overview", 503)["detail"]
        assert message in detail and str(tmp_path) not in detail
        assert client.get("/api/v1/health").status_code == 200
    finally:
        monkeypatch.undo()
        service.reset_cache()
    get("/overview")


def test_lab_works_without_pandas():
    code = """
import sys
sys.modules["pandas"] = None
from fastapi.testclient import TestClient
from app.main import app
c = TestClient(app)
assert c.get("/api/v1/boards").status_code == 200
r = c.get("/api/v1/research/overview")
assert r.status_code == 503 and "dependencies" in r.json()["detail"], r.text
"""
    done = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).parents[1], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
