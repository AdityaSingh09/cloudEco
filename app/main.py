from contextlib import asynccontextmanager

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool

from app.schemas import (
    PredictRequest,
    PredictResponse,
    AnnotateResponse,
)
from app.utils import decode_base64_image, encode_image_to_base64
from app.inference import run_prediction, get_model_info


@asynccontextmanager
async def lifespan(app: FastAPI):
    model_info = get_model_info()
    print("Model loaded successfully")
    print(f"Model path: {model_info['model_path']}")
    print(f"Classes: {model_info['class_names']}")

    # Warm up the model. The very first inference pays a JIT / lazy-init cost
    # (especially with OpenVINO), which would otherwise inflate the p95 of the
    # first few real requests.
    print("Warming up model...")
    dummy = np.zeros((320, 320, 3), dtype=np.uint8)
    run_prediction(dummy)
    print("Warmup complete")

    yield


app = FastAPI(
    title="CloudEco Urban Waste Detection API",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/")
def root():
    return {"message": "CloudEco API is running"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/api/predict", response_model=PredictResponse)
async def predict(request: PredictRequest):
    try:
        image = decode_base64_image(request.image)
        result = await run_in_threadpool(run_prediction, image, False)

        # Lightweight observability: per-stage timings straight from Ultralytics.
        # Useful for the report ("where does the time go?") and very cheap to log.
        print(
            f"infer={result['speed_inference_ms']:.1f}ms "
            f"pre={result['speed_preprocess_ms']:.1f}ms "
            f"post={result['speed_postprocess_ms']:.1f}ms "
            f"count={result['count']}"
        )

        return PredictResponse(
            uuid=request.uuid,
            count=result["count"],
            detections=result["detections"],
            boxes=result["boxes"],
            speed_preprocess_ms=result["speed_preprocess_ms"],
            speed_inference_ms=result["speed_inference_ms"],
            speed_postprocess_ms=result["speed_postprocess_ms"],
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Inference failed: {str(e)}")


@app.post("/api/annotate", response_model=AnnotateResponse)
async def annotate(request: PredictRequest):
    try:
        image = decode_base64_image(request.image)
        result = await run_in_threadpool(run_prediction, image, True)
        annotated_base64 = encode_image_to_base64(result["annotated_image"])

        return AnnotateResponse(
            uuid=request.uuid,
            annotated_image=annotated_base64,
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Annotation failed: {str(e)}")
