"""Учебное обучение RetinaNet-ResNet50-FPN на D-Fire (CC0).

Почему RetinaNet: FasterRCNN MobileNetV3 в этом окружении экспортируется в ONNX
с ошибкой Reshape в roi_heads (проверено), а RetinaNet экспортируется и даёт
корректные детекции в onnxruntime. Архитектура и COCO-инициализация —
torchvision (BSD-3-Clause).

Запуск (ML-окружение с CUDA):
    python scripts/train_dfire_retinanet.py --epochs 12 --batch-size 2
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader
from torchvision.models.detection import retinanet_resnet50_fpn_v2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "ml"))

from train_dfire_detector import (  # noqa: E402
    DFireDetection,
    collate,
    evaluate_map,
    seed_everything,
)

RESULTS = ROOT / "benchmarks" / "results"


def build_model(size: int) -> torch.nn.Module:
    model = retinanet_resnet50_fpn_v2(
        weights=None,
        weights_backbone="DEFAULT",
        num_classes=3,  # background + smoke + fire
        min_size=size,
        max_size=size,
        score_thresh=0.02,
    )
    return model


def train_epoch(model, loader, optimizer, scaler, device, epoch, accum, log_every=50):
    model.train()
    total, count, started = 0.0, 0, time.time()
    optimizer.zero_grad(set_to_none=True)
    for step, (images, targets) in enumerate(loader):
        images = [img.to(device, non_blocking=True) for img in images]
        targets = [{k: v.to(device) for k, v in t.items()} for t in targets]
        with torch.autocast("cuda", dtype=torch.float16, enabled=device.type == "cuda"):
            loss_dict = model(images, targets)
            loss = sum(loss_dict.values()) / accum
        scaler.scale(loss).backward()
        if (step + 1) % accum == 0:
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            scaler.step(optimizer)
            scaler.update()
            optimizer.zero_grad(set_to_none=True)
        total += float(loss.detach()) * accum
        count += 1
        if (step + 1) % log_every == 0:
            print(
                f"epoch {epoch} step {step + 1}/{len(loader)} loss {total / count:.4f} "
                f"{(step + 1) / (time.time() - started):.2f} it/s",
                flush=True,
            )
    return total / max(count, 1)


def export_onnx(model, path: Path, size: int) -> None:
    model = model.cpu().eval()
    dummy = torch.zeros(1, 3, size, size)
    torch.onnx.export(
        model,
        (dummy,),
        str(path),
        opset_version=17,
        input_names=["images"],
        output_names=["boxes", "scores", "labels"],
        do_constant_folding=True,
        dynamo=False,
    )


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=12)
    ap.add_argument("--batch-size", type=int, default=2)
    ap.add_argument("--accum", type=int, default=2)
    ap.add_argument("--lr", type=float, default=0.004)
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--eval-only", action="store_true")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--skip-export", action="store_true")
    args = ap.parse_args()

    seed_everything(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("device:", device, torch.cuda.get_device_name(0) if device.type == "cuda" else "")

    train_ds = DFireDetection("train", train=True)
    val_ds = DFireDetection("val")
    if args.limit:
        train_ds.files = train_ds.files[: args.limit]
    train_loader = DataLoader(
        train_ds,
        batch_size=args.batch_size,
        shuffle=True,
        num_workers=args.workers,
        collate_fn=collate,
        pin_memory=device.type == "cuda",
    )
    val_loader = DataLoader(
        val_ds,
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=args.workers,
        collate_fn=collate,
        pin_memory=device.type == "cuda",
    )
    print(f"train {len(train_ds)} | val {len(val_ds)}")

    model = build_model(args.size).to(device)
    ckpt = ROOT / "models" / "fire_smoke_retinanet.pt"
    if args.eval_only:
        saved = torch.load(ckpt, map_location=device)
        model.load_state_dict(saved["model"])
        print("loaded", ckpt, "epoch", saved.get("epoch"))

    params = [
        {"params": [p for n, p in model.named_parameters() if n.startswith("backbone")], "lr": args.lr * 0.2},
        {"params": [p for n, p in model.named_parameters() if not n.startswith("backbone")], "lr": args.lr},
    ]
    optimizer = torch.optim.SGD(params, momentum=0.9, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(args.epochs, 1))
    scaler = torch.amp.GradScaler("cuda", enabled=device.type == "cuda")

    history = []
    for epoch in range(1, (0 if args.eval_only else args.epochs) + 1):
        loss = train_epoch(model, train_loader, optimizer, scaler, device, epoch, args.accum)
        scheduler.step()
        history.append({"epoch": epoch, "train_loss": round(loss, 4)})
        print(f"epoch {epoch}: train {loss:.4f}", flush=True)
        torch.save(
            {"model": model.state_dict(), "size": args.size, "epoch": epoch},
            ckpt,
        )

    if args.smoke:
        print("smoke run: eval/export skipped")
        return

    best = torch.load(ckpt, map_location=device)
    model.load_state_dict(best["model"])
    results = {}
    for split in ("test_mixed", "test_public"):
        loader = DataLoader(
            DFireDetection(split),
            batch_size=args.batch_size,
            shuffle=False,
            num_workers=args.workers,
            collate_fn=collate,
            pin_memory=device.type == "cuda",
        )
        results[split] = evaluate_map(model, loader, device)
        print(split, json.dumps(results[split], ensure_ascii=False), flush=True)

    onnx_path = ROOT / "models" / "fire_smoke_retinanet.onnx"
    if not args.skip_export:
        export_onnx(model, onnx_path, args.size)
        print("onnx:", onnx_path, onnx_path.stat().st_size)

    run_id = datetime.now(timezone.utc).strftime("dfire-retinanet-%Y%m%d-%H%M%S")
    payload = {
        "run_id": run_id,
        "git_commit": git_commit(),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": "retinanet_resnet50_fpn_v2 (COCO init, BSD-3-Clause torchvision)",
        "dataset": "D-Fire CC0; train split + source-held-out PublicDataset test",
        "config": vars(args) | {"device": str(device)},
        "versions": {
            "torch": torch.__version__,
            "torchvision": __import__("torchvision").__version__,
            "python": sys.version.split()[0],
        },
        "history": history,
        "metrics": results,
        "onnx_bytes": onnx_path.stat().st_size if onnx_path.exists() else 0,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{run_id}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    (ROOT / "models" / "fire_smoke_retinanet.json").write_text(
        json.dumps(
            {
                "model_id": "siberia-net/dfire-retinanet-resnet50",
                "architecture": "retinanet_resnet50_fpn_v2",
                "license": "BSD-3-Clause (torchvision) + CC0 D-Fire weights",
                "input_size": args.size,
                "classes": ["smoke", "fire"],
                "sha256": sha256(onnx_path) if onnx_path.exists() else None,
                "trained_at": payload["created_at"],
                "git_commit": payload["git_commit"],
                "metrics": results,
                "config": vars(args),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print("results:", RESULTS / f"{run_id}.json")


if __name__ == "__main__":
    main()
