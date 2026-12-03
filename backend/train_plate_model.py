import argparse
from pathlib import Path

import yaml


PLATE_LABELS = {"plate", "license plate", "licence plate", "number plate"}


def validate_dataset_config(path: Path) -> dict:
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise ValueError("Dataset YAML must contain a mapping.")
    if not config.get("train") or not config.get("val") or not config.get("test"):
        raise ValueError("Dataset YAML must define train, val, and test splits.")
    names = config.get("names")
    if isinstance(names, dict):
        labels = [str(label).casefold().replace("_", " ") for label in names.values()]
    elif isinstance(names, list):
        labels = [str(label).casefold().replace("_", " ") for label in names]
    else:
        raise ValueError("Dataset YAML must define class names as a list or mapping.")
    if not labels or not any(label in PLATE_LABELS for label in labels):
        raise ValueError("Dataset must include a license-plate detection class.")
    return config


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Train and test a dedicated license-plate detector."
    )
    parser.add_argument("--data", required=True, type=Path, help="Reviewed YOLO dataset YAML.")
    parser.add_argument("--weights", required=True, type=Path, help="Existing licensed detection checkpoint.")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--project", type=Path, default=Path("runs/plate-detection"))
    parser.add_argument("--name", default="bangladesh-plates")
    args = parser.parse_args()

    data_path = args.data.expanduser().resolve(strict=True)
    weights_path = args.weights.expanduser().resolve(strict=True)
    if not data_path.is_file() or not weights_path.is_file():
        raise ValueError("Dataset YAML and model weights must be existing files.")
    if args.epochs < 1 or args.imgsz < 160:
        raise ValueError("epochs must be positive and imgsz must be at least 160.")
    validate_dataset_config(data_path)

    from ultralytics import YOLO

    model = YOLO(str(weights_path))
    if getattr(model, "task", None) not in (None, "detect"):
        raise ValueError("Training checkpoint must be an object-detection model.")
    train_result = model.train(
        data=str(data_path),
        epochs=args.epochs,
        imgsz=args.imgsz,
        project=str(args.project),
        name=args.name,
    )
    best_weights = Path(train_result.save_dir) / "weights" / "best.pt"
    if not best_weights.is_file():
        raise RuntimeError(f"Training completed without a best checkpoint at {best_weights}.")

    trained_model = YOLO(str(best_weights))
    trained_labels = {
        str(label).casefold().replace("_", " ")
        for label in trained_model.names.values()
    }
    if not trained_labels.intersection(PLATE_LABELS):
        raise ValueError("Trained checkpoint does not contain a recognized plate class.")
    metrics = trained_model.val(
        data=str(data_path),
        split="test",
        imgsz=args.imgsz,
    )
    box_metrics = getattr(metrics, "box", None)
    print(f"Best checkpoint: {best_weights.resolve()}")
    if box_metrics is not None:
        print(f"Test precision: {box_metrics.mp:.4f}")
        print(f"Test recall: {box_metrics.mr:.4f}")
        print(f"Test mAP50: {box_metrics.map50:.4f}")
        print(f"Test mAP50-95: {box_metrics.map:.4f}")
    print(
        "Copy the checkpoint to ai-models\\license_plate_detector.pt only "
        "after reviewing test results and license terms."
    )


if __name__ == "__main__":
    main()
