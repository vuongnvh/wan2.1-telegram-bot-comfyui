# Migration Guide to Windows (NVIDIA GPU Recommended)

## 1. Prerequisites
- **Python 3.10 or 3.11** (recommended for ComfyUI).
- **Git**.
- **FFmpeg**: Must be in your Windows PATH.
- **NVIDIA GPU**: Highly recommended for Wan2.1.

## 2. Installation Steps
1. **Clone this repo**:
   ```bash
   git clone <your-repo-url>
   cd ComfyUI
   ```
2. **Install ComfyUI dependencies**:
   It is recommended to use the [ComfyUI Windows Portable version](https://github.com/comfyanonymous/ComfyUI/releases).
   If installing manually:
   ```bash
   python -m venv venv
   .\venv\Scripts\activate
   pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
   pip install -r requirements.txt (from the repo)
   ```
3. **Download Models (Critical)**:
   Copy these from your Mac or download again:
   - `models/diffusion_models/Wan2.1-T2V-1.3B/`
   - `models/text_encoders/umt5-xxl/`
   - `models/vae/wan/`

4. **Setup Telegram Bot**:
   - Create a `.env` file in `telegram_bot/` with your token.
   - Edit `start_bot.bat` to point to your `COMFYUI_DIR`.

## 3. Configuration for Windows (NVIDIA)
On Windows with NVIDIA, you **DO NOT** need `--force-fp32` or MPS-specific flags.
Modify `bot.py` or your start script:
- Use `--highvram` if you have 16GB+ VRAM.
- Use `--lowvram` if you have 8GB-12GB VRAM.
- You can use `fp16` or `bf16` for much faster generation.

## 4. Run
1. Start ComfyUI.
2. Run `start_bot.bat`.
