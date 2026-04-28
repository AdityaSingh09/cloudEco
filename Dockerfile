# syntax=docker/dockerfile:1.6

# =============================================================================
# Stage 1: builder
# -----------------------------------------------------------------------------
# Heavy stage. Installs everything needed to convert `model/best_model.pt`
# into the OpenVINO IR (Ultralytics + openvino-dev). The IR directory is
# the only artefact that travels to the runtime stage.
# =============================================================================
FROM python:3.10-slim AS builder

WORKDIR /build

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    YOLO_CONFIG_DIR=/tmp/Ultralytics

RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# Two-step torch installation:
#
# 1) Install everything in requirements.txt from PyPI. This pulls
#    `ultralytics`, which transitively requests `torch>=...`, so PyPI's
#    default GPU-enabled torch wheel lands here briefly.
#
# 2) Force-reinstall torch + torchvision from PyTorch's CPU index, with
#    --no-deps so pip doesn't try to re-resolve the dependency tree (and
#    fail on the CPU index's incomplete wheel set).
#
#    Because both commands run inside the SAME `RUN` instruction, only the
#    final filesystem state — CPU-only torch — is committed to the image
#    layer. The intermediate GPU wheel is never persisted. This satisfies
#    the brief (§5.1) requirement that "PyTorch is installed using CPU-only
#    index flags".
RUN pip install --no-cache-dir -r requirements.txt \
 && pip install --no-cache-dir --force-reinstall --no-deps \
        --index-url https://download.pytorch.org/whl/cpu \
        torch torchvision

COPY model ./model

# Export .pt -> OpenVINO IR. imgsz=320 matches the inference config in
# app/inference.py. half=False / dynamic=False produce a static FP32 graph,
# which is the most predictable for benchmarking on a CPU.
RUN python -c "from ultralytics import YOLO; \
    YOLO('model/best_model.pt').export(format='openvino', imgsz=320, half=False, dynamic=False)" \
 && ls model/best_model_openvino_model

# =============================================================================
# Stage 2: runtime
# -----------------------------------------------------------------------------
# Minimal stage. Installs the runtime deps fresh, copies just the exported
# IR from the builder (NOT the original .pt), and runs as a non-root user.
# =============================================================================
FROM python:3.10-slim AS runtime

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    YOLO_CONFIG_DIR=/tmp/Ultralytics

RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --shell /bin/bash --uid 1000 appuser \
 && mkdir -p /tmp/Ultralytics \
 && chown -R appuser:appuser /tmp/Ultralytics /app

COPY requirements.txt .

# Same two-step pattern as the builder stage: install everything from
# PyPI, then force-reinstall CPU-only torch on top.
RUN pip install --no-cache-dir -r requirements.txt \
 && pip install --no-cache-dir --force-reinstall --no-deps \
        --index-url https://download.pytorch.org/whl/cpu \
        torch torchvision

# Application source.
COPY --chown=appuser:appuser app ./app

# Pre-built OpenVINO IR, lifted from the builder. The original .pt is
# intentionally not copied — at runtime we only need the IR.
COPY --from=builder --chown=appuser:appuser \
     /build/model/best_model_openvino_model ./model/best_model_openvino_model

USER appuser

EXPOSE 8000

# 1-vCPU pod tuning:
#   --workers 1            : multiple workers would fight over the same core
#                            and double model RAM
#   --limit-concurrency 16 : backpressure; new requests get 503 instead of
#                            unbounded queueing once the pod is saturated
#   --timeout-keep-alive 5 : recycle TCP slots faster under sustained load
#   --no-access-log        : per-request stdout I/O is surprisingly expensive
#                            at high RPS
CMD ["uvicorn", "app.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "1", \
     "--limit-concurrency", "16", \
     "--timeout-keep-alive", "5", \
     "--no-access-log"]
