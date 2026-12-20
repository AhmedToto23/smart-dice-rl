"""Offline export of the historical SMART DICE results. Not used by the web application.

python export_results.py --pickle PATH [--notebook PATH] [--out data/v1] [--force]
python export_results.py --verify data/v1
"""
import argparse
import gzip
import hashlib
import json
import pickle
import platform
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

SCHEMA_VERSION = "1.0.0"
SOURCE_SHA256 = "7d11f40fd6aeb8fe4c72ffae7cffd5206745b46a6191950ad65552c77b61b4aa"
DATA_FILES = ["boards.json", "runs.csv", "checkpoints.csv.gz", "curves.npz", "q_tables.npz"]
FIELDS = ["runs", "boards", "train", "evaluation", "final", "q_tables"]


class PilotResults(tuple):
    """Placeholder for the notebook's NamedTuple: same field order, no behaviour."""

    def __new__(cls, *fields):
        return super().__new__(cls, fields)


ALLOWED = {
    "numpy": {"dtype", "ndarray"},
    "numpy._core.multiarray": {"_reconstruct"},
    "numpy._core.numeric": {"_frombuffer"},
    "pandas.core.frame": {"DataFrame"},
    "pandas.core.internals.managers": {"BlockManager"},
    "pandas._libs.internals": {"_unpickle_block"},
    "pandas.core.indexes.base": {"_new_Index", "Index"},
    "pandas.core.indexes.range": {"RangeIndex"},
    "builtins": {"slice"},
}


class RestrictedUnpickler(pickle.Unpickler):
    def find_class(self, module, name):
        if (module, name) == ("__main__", "PilotResults"):
            return PilotResults
        if name in ALLOWED.get(module, ()):
            return super().find_class(module, name)
        raise pickle.UnpicklingError(f"Blocked global: {module}.{name}")


def load_source(path: Path) -> dict:
    with open(path, "rb") as handle:
        result = RestrictedUnpickler(handle).load()
    if len(result) != len(FIELDS):
        raise ValueError("Unexpected PilotResults layout.")
    return dict(zip(FIELDS, result))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def board_hash(board: dict) -> str:
    core = {k: board[k] for k in ("n", "snakes", "ladders")}
    return hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def require(condition, message: str) -> None:
    if not condition:
        raise ValueError(f"Source validation failed: {message}")


def validate(src: dict) -> None:
    """Stop, rather than drop or repair anything, if the source is inconsistent."""
    runs, boards, train, cp, final, q = (src[f] for f in FIELDS)
    ids = set(runs.run_id)
    require(runs.run_id.is_unique and final.run_id.is_unique, "duplicate run_id")
    require(ids == set(final.run_id) == set(q) == set(train.run_id) == set(cp.run_id), "run_id sets differ")
    require(not boards.duplicated(["board_seed", "n"]).any(), "duplicate board")
    keys = set(zip(boards.board_seed, boards.n))
    require(set(zip(runs.board_seed, runs.n)) <= keys, "run references a missing board")
    shared = [c for c in runs.columns if c in final.columns]
    a, b = (f.set_index("run_id").sort_index() for f in (runs[shared], final[shared]))
    require(a.equals(b), "runs and final disagree on shared columns")
    for r in runs.itertuples():
        require(q[r.run_id].shape == (r.n + 1, 6), f"Q shape of run {r.run_id}")
    require(not cp.duplicated(["run_id", "episode"]).any(), "duplicate checkpoint")
    require((cp.groupby("run_id").size() == runs.set_index("run_id").n_checkpoints).all(), "checkpoint count")
    require((train["return"] == -train.steps).all(), "return is not -steps")


def board_records(boards: pd.DataFrame) -> list[dict]:
    records = []
    for b in boards.itertuples():
        record = {
            "board_id": f"n{b.n}_s{b.board_seed}", "n": int(b.n), "board_seed": int(b.board_seed),
            "n_snakes": int(b.n_snakes), "n_ladders": int(b.n_ladders), "optimal_moves": int(b.optimal_moves),
            "snakes": sorted([int(k), int(v)] for k, v in b.snakes.items()),
            "ladders": sorted([int(k), int(v)] for k, v in b.ladders.items()),
        }
        records.append({**record, "sha256": board_hash(record)})
    return records


def curve_arrays(src: dict) -> dict:
    """Lossless: every training episode, as (runs x episodes) arrays per board size."""
    runs, train = src["runs"], src["train"]
    ordered = train.sort_values(["run_id", "episode"], kind="stable")
    size_of = ordered.run_id.map(runs.set_index("run_id").n)
    arrays = {}
    for n, group in ordered.groupby(size_of, sort=True):
        ids = np.sort(group.run_id.unique())
        episodes = int(runs.loc[runs.n == n, "n_episodes"].iloc[0])
        shape = (len(ids), episodes)
        require((group.episode.to_numpy().reshape(shape) == np.arange(1, episodes + 1)).all(), "episode gaps")
        epsilon = group.epsilon.to_numpy().reshape(shape)
        require((epsilon == epsilon[0]).all(), f"epsilon differs between runs for n={n}")
        require(group.steps.max() <= np.iinfo(np.int16).max, "steps overflow")
        arrays[f"n{n}_run_id"] = ids.astype(np.int64)
        arrays[f"n{n}_steps"] = group.steps.to_numpy().reshape(shape).astype(np.int16)
        arrays[f"n{n}_epsilon"] = epsilon[0]
        for name in ("terminated", "truncated"):
            arrays[f"n{n}_{name}"] = group[name].to_numpy().reshape(shape)
    return arrays


def export(pickle_path: Path, out: Path, notebook: Path | None = None, force=False, allow_unknown=False) -> None:
    if out.exists() and not force:
        raise FileExistsError(f"{out} exists. Use --force to replace it.")
    source_hash = sha256_file(pickle_path)
    if source_hash != SOURCE_SHA256 and not allow_unknown:
        raise ValueError(f"Unrecognised source file (SHA-256 {source_hash}).")
    src = load_source(pickle_path)
    validate(src)
    runs, final, cp = src["runs"], src["final"], src["evaluation"]
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=out.parent))
    try:
        boards = board_records(src["boards"])
        (tmp / "boards.json").write_text(json.dumps({"schema_version": SCHEMA_VERSION, "boards": boards}, indent=1),
                                         encoding="utf-8", newline="\n")
        final_only = [c for c in final.columns if c not in runs.columns]
        table = runs.merge(final[["run_id", *final_only]], on="run_id", how="left", validate="1:1")
        table["board_id"] = [f"n{n}_s{s}" for n, s in zip(table.n, table.board_seed)]
        table.to_csv(tmp / "runs.csv", index=False, lineterminator="\n")
        with open(tmp / "checkpoints.csv.gz", "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
            gz.write(cp.to_csv(index=False, lineterminator="\n").encode("utf-8"))
        np.savez_compressed(tmp / "curves.npz", **curve_arrays(src))
        np.savez_compressed(tmp / "q_tables.npz", **{f"q_{i}": src["q_tables"][i] for i in runs.run_id})

        def missing(frame):
            return {c: int(v) for c, v in frame.isna().sum().items() if v}

        manifest = {
            "schema_version": SCHEMA_VERSION,
            "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "provenance": {
                "source_file": pickle_path.name, "source_sha256": source_hash,
                "source_bytes": pickle_path.stat().st_size, "source_fields": FIELDS,
                "notebook_file": notebook.name if notebook else None,
                "notebook_sha256": sha256_file(notebook) if notebook else None,
                "notebook_note": "Recorded for provenance. Not executed; algorithm audit pending.",
                "exporter_sha256": sha256_file(Path(__file__)),
                "python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
            },
            "counts": {"boards": len(boards), "runs": len(table), "checkpoints": len(cp),
                       "q_tables": len(src["q_tables"]), "training_episodes": len(src["train"])},
            "columns": {"runs_source": list(runs.columns), "final_source": list(final.columns),
                        "runs_csv": list(table.columns), "checkpoints": list(cp.columns)},
            "missing_values": {"runs": missing(runs), "final": missing(final), "checkpoints": missing(cp),
                               "q_table_nan_cells": int(sum(np.isnan(a).sum() for a in src["q_tables"].values()))},
            "q_table_layout": "shape (n+1, 6); row = square, column = die-1; NaN = illegal action or unused row 0",
            "files": {f: {"sha256": sha256_file(tmp / f), "bytes": (tmp / f).stat().st_size} for f in DATA_FILES},
            "board_sha256": {b["board_id"]: b["sha256"] for b in boards},
            "run_to_board": {str(i): b for i, b in zip(table.run_id, table.board_id)},
        }
        (tmp / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8", newline="\n")
        if out.exists():
            shutil.rmtree(out)
        tmp.rename(out)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp)


def verify(data: Path) -> list[str]:
    """Return integrity problems; an empty list means the dataset matches its manifest."""
    manifest = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    problems = []
    if manifest["schema_version"] != SCHEMA_VERSION:
        problems.append("unsupported schema version")
    if set(manifest["files"]) != set(DATA_FILES):
        problems.append("manifest file list differs")
    for name, info in manifest["files"].items():
        if not (data / name).is_file() or sha256_file(data / name) != info["sha256"]:
            problems.append(f"hash mismatch: {name}")
    return problems


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pickle", type=Path)
    parser.add_argument("--notebook", type=Path)
    parser.add_argument("--out", type=Path, default=Path(__file__).parent / "data" / "v1")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--allow-unknown-source", action="store_true", help="only for a file you produced and trust")
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify:
        issues = verify(args.verify)
        print("\n".join(issues) or "OK: all file hashes match the manifest.")
        raise SystemExit(1 if issues else 0)
    if not args.pickle:
        parser.error("--pickle is required")
    export(args.pickle, args.out, args.notebook, args.force, args.allow_unknown_source)
    print(f"Exported to {args.out}")
