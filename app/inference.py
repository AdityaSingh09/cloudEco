import os
from pathlib import Path
from typing import Dict, Any, List

os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

import torch
from ultralytics import YOLO

torch.set_num_threads(1)
torch.set_num_interop_threads(1)

MODEL_PATH = Path(__file__).resolve().parent.parent / "model" / "best_model_openvino_model"

if not MODEL_PATH.exists():
    raise FileNotFoundError(f"OpenVINO model folder not found at: {MODEL_PATH}")

model = YOLO(str(MODEL_PATH), task="detect")


def get_model_info() -> Dict[str, Any]:
    return {
        "model_path": str(MODEL_PATH),
        "class_names": model.names
    }


def run_prediction(image, want_annotation: bool = False) -> Dict[str, Any]:
    """
    Run YOLO inference on an OpenCV image and return formatted results.
    """
    results = model.predict(
        source=image,
        imgsz=320,
        conf=0.25,
        iou=0.45,
        verbose=False,
        device="cpu",
    )

    result = results[0]

    detections: List[str] = []
    boxes_output: List[Dict[str, float]] = []

    if result.boxes is not None:
        for box in result.boxes:
            cls_id = int(box.cls[0].item())
            conf = float(box.conf[0].item())
            xyxy = box.xyxy[0].tolist()

            x1, y1, x2, y2 = xyxy
            width = x2 - x1
            height = y2 - y1
            class_name = model.names[cls_id]

            detections.append(class_name)
            boxes_output.append(
                {
                    "x": round(x1, 2),
                    "y": round(y1, 2),
                    "width": round(width, 2),
                    "height": round(height, 2),
                    "probability": round(conf, 4),
                }
            )

    speed = result.speed if result.speed else {}

    output = {
        "count": len(detections),
        "detections": detections,
        "boxes": boxes_output,
        "speed_preprocess_ms": round(float(speed.get("preprocess", 0.0)), 4),
        "speed_inference_ms": round(float(speed.get("inference", 0.0)), 4),
        "speed_postprocess_ms": round(float(speed.get("postprocess", 0.0)), 4),
    }

    if want_annotation:
        output["annotated_image"] = result.plot()

    return output