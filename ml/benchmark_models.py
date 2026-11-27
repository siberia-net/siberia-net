"""Сравнительный benchmark доступных ONNX-классификаторов.

Usage:
  python scripts/benchmark_models.py
  python scripts/benchmark_models.py --models pyronear/rexnet1_0x pyronear/resnet18
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app"))

from vision import model_registry  # noqa: E402
from vision.evaluation import evaluate_model  # noqa: E402

DEFAULT_MANIFEST = ROOT / "benchmarks" / "manifest_openfire_val_smoke.json"


def _card_path(architecture: str) -> Path:
    return ROOT / "models" / "model_cards" / f"{architecture}.md"


def _update_card(entry: dict, result: dict) -> None:
    path = _card_path(entry["architecture"])
    if not path.exists():
        return
    metrics = result["metrics"]
    runtime = result["runtime"]
    benchmark = f"""## Benchmark

| Метрика | Значение |
|---|---|
| Выборка | {metrics['n']} ({metrics['positives']} fire / {metrics['negatives']} no-fire), OpenFire validation |
| Accuracy | {metrics['accuracy']:.3f} (95% CI {metrics['accuracy_ci95'][0]:.3f}–{metrics['accuracy_ci95'][1]:.3f}) |
| Precision | {metrics['precision']:.3f} |
| Recall | {metrics['recall']:.3f} |
| F1 | {metrics['f1']:.3f} |
| FPR | {metrics['false_positive_rate']:.3f} |
| Brier | {metrics['brier']:.3f} |
| ECE (10 bins) | {metrics['ece']:.3f} |
| Latency mean / p95 | {runtime['latency_mean_ms']} / {runtime['latency_p95_ms']} ms |
| RAM delta | {runtime['ram_delta_mb']} MB |
| Порог | {metrics['threshold']} |

Smoke benchmark, не промышленная валидация. Источник и ограничения —
`benchmarks/results/{result['run_id']}/summary.json`.
"""
    text = path.read_text(encoding="utf-8")
    head = text.split("## Benchmark")[0].rstrip() + "\n\n" + benchmark
    path.write_text(head, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--models", nargs="*")
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--run-id", default=None)
    args = ap.parse_args()

    manifest_path = Path(args.manifest)
    if not manifest_path.exists():
        print(f"manifest not found: {manifest_path}. Run scripts/prepare_benchmark.py first.")
        return 1
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    run_id = args.run_id or datetime.now(timezone.utc).strftime("openfire-val-%Y%m%d-%H%M%S")
    out_dir = ROOT / "benchmarks" / "results" / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    entries = model_registry.available_models()
    if args.models:
        wanted = set(args.models)
        entries = [e for e in entries if e["model_id"] in wanted]
    if not entries:
        print("no local models available")
        return 1

    results = []
    for entry in entries:
        mid = entry["model_id"]
        print(f"== {mid}")
        try:
            result = evaluate_model(mid, manifest_path, threshold=args.threshold)
        except Exception as exc:
            print(f"FAIL {mid}: {type(exc).__name__}: {exc}")
            model_registry.update_registry(
                model_id=mid,
                fields={
                    "verification_status": "VERIFIED_RUNTIME"
                    if entry.get("verification_status") != "REJECTED"
                    else "REJECTED",
                    "benchmark_results": {
                        "run_id": run_id,
                        "error": f"{type(exc).__name__}: {exc}",
                    },
                },
            )
            continue
        result["run_id"] = run_id
        result["evaluated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        path = out_dir / f"{entry['architecture']}.json"
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        summary = {
            "run_id": run_id,
            "model_id": mid,
            "path": str(path.relative_to(ROOT)).replace("\\", "/"),
            "dataset": result["dataset"]["name"],
            "n": result["metrics"]["n"],
            "threshold": result["metrics"]["threshold"],
            "accuracy": result["metrics"]["accuracy"],
            "precision": result["metrics"]["precision"],
            "recall": result["metrics"]["recall"],
            "f1": result["metrics"]["f1"],
            "fpr": result["metrics"]["false_positive_rate"],
            "brier": result["metrics"]["brier"],
            "ece": result["metrics"]["ece"],
            "latency_mean_ms": result["runtime"]["latency_mean_ms"],
            "latency_p95_ms": result["runtime"]["latency_p95_ms"],
            "ram_delta_mb": result["runtime"]["ram_delta_mb"],
            "model_size_mb": result["runtime"]["model_size_mb"],
            "evaluated_at": result["evaluated_at"],
        }
        model_registry.update_registry(
            model_id=mid,
            fields={
                "verification_status": "VERIFIED_RUNTIME",
                "benchmark_results": summary,
            },
        )
        _update_card(entry, result)
        results.append({"entry": entry, "result": result, "summary": summary})

    if not results:
        print("all models failed")
        return 1

    baseline_id = "pyronear/rexnet1_0x"
    by_id = {r["entry"]["model_id"]: r for r in results}
    baseline = by_id.get(baseline_id)
    best = max(results, key=lambda r: (r["summary"]["f1"], r["summary"]["accuracy"], -r["summary"]["latency_mean_ms"]))
    selection_note = "baseline сохранён: альтернативы не дали измеримого прироста F1 ≥ 0.02"
    chosen = baseline or best
    if baseline and best["entry"]["model_id"] != baseline_id:
        if best["summary"]["f1"] >= baseline["summary"]["f1"] + 0.02 and best["summary"]["accuracy"] >= baseline["summary"]["accuracy"]:
            chosen = best
            selection_note = (
                f"выбран {best['entry']['model_id']}: F1 {best['summary']['f1']:.3f} "
                f"против {baseline['summary']['f1']:.3f} у baseline (порог 0.5, smoke benchmark)"
            )
    registry = model_registry.load_registry()
    for model in registry["models"]:
        model["selected"] = model["model_id"] == chosen["entry"]["model_id"]
        if model["model_id"] == chosen["entry"]["model_id"]:
            model["selection_note"] = selection_note
    registry["default_model_id"] = chosen["entry"]["model_id"]
    registry["selected_model_id"] = chosen["entry"]["model_id"]
    registry["benchmark_run_id"] = run_id
    registry["selection_note"] = selection_note
    model_registry.REGISTRY_PATH.write_text(
        json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    results_sorted = sorted(results, key=lambda r: r["summary"]["f1"], reverse=True)
    summary = {
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dataset": {
            "name": manifest["name"],
            "source": manifest["source"],
            "license": manifest["license"],
            "split": manifest["split"],
            "counts": manifest["counts"],
            "caveats": manifest.get("caveats", []),
        },
        "threshold": args.threshold,
        "selected_model_id": chosen["entry"]["model_id"],
        "selection_note": selection_note,
        "models": [r["summary"] for r in results_sorted],
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lines = [
        f"# Benchmark {run_id}",
        "",
        f"Датасет: {manifest['name']} · {manifest['license']} · split={manifest['split']} · "
        f"{manifest['counts']['fire']} fire / {manifest['counts']['no_fire']} no-fire",
        "",
        "Smoke benchmark, не промышленная валидация. Модели обучались на train-сплите; "
        "validation мог использоваться при выборе модели.",
        "",
        "| Модель | Размер | Accuracy | Precision | Recall | F1 | FPR | Brier | ECE | Latency p95 | RAM Δ |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results_sorted:
        s = r["summary"]
        lines.append(
            f"| {r['entry']['architecture']} | {s['model_size_mb']} MB | {s['accuracy']:.3f} | "
            f"{s['precision']:.3f} | {s['recall']:.3f} | {s['f1']:.3f} | {s['fpr']:.3f} | "
            f"{s['brier']:.3f} | {s['ece']:.3f} | {s['latency_p95_ms']} ms | {s['ram_delta_mb']} MB |"
        )
    lines += ["", f"**Выбор:** {selection_note}", ""]
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"\nresults: {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
