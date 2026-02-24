#!/bin/bash
# ============================================
# ComfyUI Launch Script - Apple Silicon M1 (16GB)
# Optimized for Wan2.1 Video Generation
# ============================================

# --- MPS (Metal Performance Shaders) Environment ---
# Required: Allow MPS fallback for unsupported ops (Conv3D, grid_sampler_3d)
export PYTORCH_ENABLE_MPS_FALLBACK=1

# Prevent MPS memory fragmentation
export PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.0

# --- Navigate to ComfyUI directory ---
cd "$(dirname "$0")"

# --- Activate virtual environment ---
source venv/bin/activate

# --- Launch ComfyUI ---
# --force-fp32   : Force FP32 precision (MPS crashes with fp16 mixed precision)
# --lowvram      : Aggressively manage memory (critical for 16GB)
# --preview-method auto : Enable live preview during generation
python main.py \
    --force-fp32 \
    --lowvram \
    --preview-method auto \
    "$@"
