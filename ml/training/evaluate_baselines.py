"""Classical baselines and unified comparison on the PlantDoc Clean split.

Trains DummyClassifier (most_frequent) and HOG + LinearSVC on the exact
group-disjoint manifest split (ml/datasets/plantdoc-clean.json), selects the
SVM regularisation constant on validation, and evaluates once on test.
Also re-measures test accuracy and CPU inference time of the two ONNX field
models through the production ``AgroVisionModel`` pipeline.

Run:
    .venv\\Scripts\\python.exe ml\\training\\evaluate_baselines.py
"""

from __future__ import annotations

import hashlib
import json
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from sklearn.dummy import DummyClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
MANIFEST = ROOT / "ml" / "datasets" / "plantdoc-clean.json"
DATA_ROOT = ROOT / "data" / "agro" / "plantdoc" / "PlantDoc-Dataset-master"
OUT = ROOT / "ml" / "training" / "results" / "plantdoc-baselines.json"

MODEL_PATHS = {
    "mobilenetv3_small_clean": ROOT
    / "desktop/src-tauri/target/release/resources/kardon-server/_internal/models/agro/plantdoc-mobilenetv3-clean/model.onnx",
    "efficientnet_b0_clean": ROOT / "models/agro/plantdoc-efficientnet-b0-clean/model.onnx",
}

HOG_KWARGS = {
    "image_size": [64, 64],
    "cell_size": [8, 8],
    "block_size": [2, 2],
    "block_stride": [1, 1],
    "orientation_bins": 9,
    "orientation_range_deg": [0, 180],
    "block_norm": "L2-Hys (clip 0.2)",
    "grayscale": True,
}
CELL = 8
CELLS = 8
BINS = 9
BLOCKS = CELLS - 1


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest() -> tuple[dict[str, Any], list[dict[str, Any]], list[str], dict[str, list[dict[str, Any]]]]:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    classes = list(manifest["classes"])
    by_split: dict[str, list[dict[str, Any]]] = {"train": [], "val": [], "test": []}
    for item in manifest["files"]:
        by_split[item["split"]].append(item)
    return manifest, manifest["files"], classes, by_split


def image_path(item: dict[str, Any]) -> Path:
    path = DATA_ROOT / item["path"]
    if not path.is_file():
        raise FileNotFoundError(path)
    return path


def hog_features(image: Image.Image) -> np.ndarray:
    """Dense unsigned HOG: 64x64 grayscale, 8x8 cells, 2x2 blocks, 9 bins, L2-Hys."""
    gray = np.asarray(image.convert("L").resize((64, 64), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
    gx = np.zeros_like(gray)
    gy = np.zeros_like(gray)
    gx[:, 1:-1] = gray[:, 2:] - gray[:, :-2]
    gy[1:-1, :] = gray[2:, :] - gray[:-2, :]
    magnitude = np.sqrt(gx * gx + gy * gy)
    angle = np.degrees(np.arctan2(gy, gx)) % 180.0
    position = angle / 20.0
    bin0 = np.floor(position).astype(np.int32) % BINS
    frac = (position - np.floor(position)).astype(np.float32)
    rows, cols = np.indices(gray.shape)
    cell_index = ((rows // CELL) * CELLS + (cols // CELL)).reshape(-1)
    bin0_flat = bin0.reshape(-1)
    bin1_flat = (bin0_flat + 1) % BINS
    mag_flat = magnitude.reshape(-1)
    frac_flat = frac.reshape(-1)
    hist = np.zeros((CELLS * CELLS, BINS), dtype=np.float32)
    np.add.at(hist, (cell_index, bin0_flat), mag_flat * (1.0 - frac_flat))
    np.add.at(hist, (cell_index, bin1_flat), mag_flat * frac_flat)
    hist = hist.reshape(CELLS, CELLS, BINS)
    parts: list[np.ndarray] = []
    for block_row in range(BLOCKS):
        for block_col in range(BLOCKS):
            block = hist[block_row : block_row + 2, block_col : block_col + 2, :].reshape(-1)
            norm = float(np.sqrt(np.sum(block * block) + 1e-6))
            block = np.minimum(block / norm, 0.2)
            norm = float(np.sqrt(np.sum(block * block) + 1e-6))
            parts.append(block / norm)
    return np.concatenate(parts).astype(np.float32)


def timed_calls(items: list[dict[str, Any]], fn) -> tuple[list[int], dict[str, Any]]:
    predictions: list[int] = []
    timings: list[float] = []
    for item in items:
        with Image.open(image_path(item)) as opened:
            image = opened.convert("RGB")
        started = time.perf_counter()
        prediction = fn(image)
        timings.append((time.perf_counter() - started) * 1000.0)
        predictions.append(int(prediction))
    ordered = sorted(timings)
    return predictions, {
        "device": "CPU",
        "images": len(timings),
        "median_ms": round(statistics.median(timings), 3),
        "p95_ms": round(ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))], 3),
        "total_seconds": round(sum(timings) / 1000.0, 3),
        "method": "one image at a time; preprocessing included; image file open/decode excluded",
    }


def metrics(y_true: list[int], y_pred: list[int]) -> dict[str, Any]:
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "errors": int(len(y_true) - sum(int(a == b) for a, b in zip(y_true, y_pred))),
    }


def feature_split(split: list[dict[str, Any]], class_index: dict[str, int]) -> tuple[np.ndarray, list[int]]:
    features: list[np.ndarray] = []
    labels: list[int] = []
    for item in split:
        with Image.open(image_path(item)) as opened:
            image = opened.convert("RGB")
        features.append(hog_features(image))
        labels.append(class_index[item["class"]])
    return np.stack(features), labels


def main() -> int:
    manifest, _files, classes, by_split = load_manifest()
    class_index = {name: index for index, name in enumerate(classes)}
    y_train = [class_index[item["class"]] for item in by_split["train"]]
    y_val = [class_index[item["class"]] for item in by_split["val"]]
    y_test = [class_index[item["class"]] for item in by_split["test"]]

    # DummyClassifier ignores pixels; evaluate on labels only.
    dummy = DummyClassifier(strategy="most_frequent", random_state=42)
    dummy.fit([[0]] * len(y_train), y_train)
    dummy_val = dummy.predict([[0]] * len(y_val)).tolist()
    dummy_test = dummy.predict([[0]] * len(y_test)).tolist()
    dummy_time_started = time.perf_counter()
    for _ in range(len(y_test)):
        dummy.predict([[0]])
    dummy_elapsed = (time.perf_counter() - dummy_time_started) * 1000.0

    # HOG features for train/val/test, streamed image by image to bound memory.
    started = time.perf_counter()
    x_train, train_labels = feature_split(by_split["train"], class_index)
    x_val, val_labels = feature_split(by_split["val"], class_index)
    x_test, test_labels = feature_split(by_split["test"], class_index)
    feature_seconds = round(time.perf_counter() - started, 2)

    c_scores: dict[str, float] = {}
    best_c = 1.0
    best_val_f1 = -1.0
    best_model: LinearSVC | None = None
    for c_value in (0.01, 0.1, 1.0, 10.0):
        candidate = LinearSVC(C=c_value, max_iter=20000, tol=1e-4, random_state=42)
        candidate.fit(x_train, train_labels)
        score = float(f1_score(y_val, candidate.predict(x_val), average="macro", zero_division=0))
        c_scores[f"{c_value:g}"] = round(score, 4)
        if score > best_val_f1:
            best_val_f1, best_c, best_model = score, c_value, candidate
    assert best_model is not None

    hog_val_pred = best_model.predict(x_val).tolist()
    hog_test_pred = best_model.predict(x_test).tolist()

    test_predictions, hog_timing = timed_calls(
        by_split["test"],
        lambda image: best_model.predict(hog_features(image)[None, :])[0],
    )
    assert test_predictions == hog_test_pred

    baselines: dict[str, Any] = {
        "dummy_most_frequent": {
            "type": "DummyClassifier(strategy=most_frequent)",
            "config": {"strategy": "most_frequent", "random_state": 42},
            "train_images": len(y_train),
            "val_images": len(y_val),
            "test_images": len(y_test),
            "majority_class": classes[int(dummy.predict([[0]])[0])],
            "val": metrics(y_val, dummy_val),
            "test": metrics(y_test, dummy_test),
            "inference": {
                "device": "CPU",
                "images": len(y_test),
                "median_ms": round(dummy_elapsed / len(y_test), 4),
                "method": "predict() on constant feature; no image preprocessing",
            },
        },
        "hog_linear_svm": {
            "type": "HOG (numpy dense unsigned) + LinearSVC (scikit-learn)",
            "config": {
                **HOG_KWARGS,
                "feature_dimensions": int(x_train.shape[1]),
                "classifier": "LinearSVC",
                "selected_C": best_c,
                "C_grid": [0.01, 0.1, 1.0, 10.0],
                "val_macro_f1_by_C": c_scores,
                "random_state": 42,
                "feature_extraction_seconds_for_splits": feature_seconds,
            },
            "train_images": len(y_train),
            "val_images": len(y_val),
            "test_images": len(y_test),
            "val": metrics(y_val, hog_val_pred),
            "test": metrics(y_test, hog_test_pred),
            "inference": hog_timing,
        },
    }

    # Re-measure ONNX production models on the same 502 test images.
    from kardon.agro.vision import AgroVisionModel

    onnx_results: dict[str, Any] = {}
    for model_id, model_path in MODEL_PATHS.items():
        if not model_path.is_file():
            onnx_results[model_id] = {"available": False, "reason": f"model file not found: {model_path}"}
            continue
        model = AgroVisionModel(model_path)
        model._load()  # warm-up ONNX session before timing
        predictions, timing = timed_calls(
            by_split["test"], lambda image, m=model: int(np.argmax(m.probabilities(image)))
        )
        onnx_results[model_id] = {
            "available": True,
            "model_path": str(model_path.relative_to(ROOT)),
            "model_sha256": sha256_file(model_path),
            "train_images": len(y_train),
            "val_images": len(y_val),
            "test_images": len(y_test),
            "test": metrics(y_test, predictions),
            "inference": timing,
        }

    # Reference metrics from saved artifacts for the MobileNetV3-Small clean baseline.
    experiments = json.loads((ROOT / "ml" / "experiments.json").read_text(encoding="utf-8"))
    clean_entry = next(
        entry for entry in experiments if "baseline_mobilenetv3_clean" in (entry.get("metrics") or {})
    )
    baseline_ref = clean_entry["metrics"]["baseline_mobilenetv3_clean"]
    ref_accuracy = float(baseline_ref["test_accuracy"])
    ref_macro_f1 = float(baseline_ref["test_macro_f1"])
    ref_errors = int(round(len(y_test) * (1.0 - ref_accuracy)))
    metrics_path = ROOT / "models/agro/plantdoc-efficientnet-b0-clean/metrics.json"
    stored = json.loads(metrics_path.read_text(encoding="utf-8"))

    comparison = [
        {
            "model": "DummyClassifier (most_frequent)",
            "role": "baseline",
            "accuracy": baselines["dummy_most_frequent"]["test"]["accuracy"],
            "macro_f1": baselines["dummy_most_frequent"]["test"]["macro_f1"],
            "train_images": len(y_train),
            "val_images": len(y_val),
            "test_images": len(y_test),
            "errors": baselines["dummy_most_frequent"]["test"]["errors"],
            "inference_ms_median": baselines["dummy_most_frequent"]["inference"]["median_ms"],
            "inference_ms_p95": None,
        },
        {
            "model": "HOG + LinearSVC",
            "role": "classical_baseline",
            "accuracy": baselines["hog_linear_svm"]["test"]["accuracy"],
            "macro_f1": baselines["hog_linear_svm"]["test"]["macro_f1"],
            "train_images": len(y_train),
            "val_images": len(y_val),
            "test_images": len(y_test),
            "errors": baselines["hog_linear_svm"]["test"]["errors"],
            "inference_ms_median": baselines["hog_linear_svm"]["inference"]["median_ms"],
            "inference_ms_p95": baselines["hog_linear_svm"]["inference"]["p95_ms"],
        },
        {
            "model": "MobileNetV3-Small clean",
            "role": "cnn_baseline",
            "accuracy": round(ref_accuracy, 4),
            "macro_f1": round(ref_macro_f1, 4),
            "train_images": len(y_train),
            "val_images": len(y_val),
            "test_images": len(y_test),
            "errors": ref_errors,
            "inference_ms_median": onnx_results.get("mobilenetv3_small_clean", {}).get("inference", {}).get("median_ms"),
            "inference_ms_p95": onnx_results.get("mobilenetv3_small_clean", {}).get("inference", {}).get("p95_ms"),
            "reconfirmed_from_onnx": onnx_results.get("mobilenetv3_small_clean", {}).get("test"),
        },
        {
            "model": "EfficientNet-B0 clean (active)",
            "role": "primary_field",
            "accuracy": float(stored["test_accuracy"]),
            "macro_f1": float(stored["test_macro_f1"]),
            "train_images": len(y_train),
            "val_images": len(y_val),
            "test_images": len(y_test),
            "errors": int(round(len(y_test) * (1.0 - float(stored["test_accuracy"])))),
            "inference_ms_median": onnx_results.get("efficientnet_b0_clean", {}).get("inference", {}).get("median_ms"),
            "inference_ms_p95": onnx_results.get("efficientnet_b0_clean", {}).get("inference", {}).get("p95_ms"),
            "reconfirmed_from_onnx": onnx_results.get("efficientnet_b0_clean", {}).get("test"),
        },
    ]

    payload = {
        "schema": "kardon.plantdoc-comparison/1",
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "dataset": {
            "name": manifest["name"],
            "manifest": "ml/datasets/plantdoc-clean.json",
            "manifest_digest": manifest.get("content_digest"),
            "source": manifest.get("source"),
            "license": manifest.get("license"),
            "classes": len(classes),
            "train_images": len(y_train),
            "val_images": len(y_val),
            "test_images": len(y_test),
        },
        "baselines": baselines,
        "onnx_remeasurement": onnx_results,
        "comparison": comparison,
        "notes": [
            "All models use the same group-disjoint PlantDoc Clean split; no test images were used for training or model selection.",
            "Dummy and HOG+SVM were trained in this run; CNN metrics are taken from saved artifacts and re-checked against ONNX predictions on the same test set.",
            "Inference time is measured once in this run on this machine's CPU, one image at a time; it is hardware-dependent, not a benchmark of every target PC.",
            "The clean test split was previously used during development of the active CNN models; treat the test numbers as developmental estimates.",
        ],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(comparison, ensure_ascii=False, indent=2))
    print("saved", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
