#!/usr/bin/env python3
"""
Telegram Bot - ComfyUI Video AI Controller
Commands:
  /start  - Bật ComfyUI server
  /stop   - Tắt ComfyUI server
  /status - Kiểm tra trạng thái server
  /gen <prompt> - Sinh 1 clip ~5 giây
  /short <chủ đề> - Sinh video TikTok ~15-25 giây (4 cảnh tự động)
"""

import os, sys, json, time, glob, subprocess, asyncio, logging, re, concurrent.futures
from pathlib import Path
from dotenv import load_dotenv
from telegram import Update, BotCommand
from telegram.ext import Application, CommandHandler, ContextTypes
import requests

# --- Config ---
load_dotenv(Path(__file__).parent / ".env")
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
COMFYUI_DIR = os.getenv("COMFYUI_DIR", "/Users/mac2/ComfyUI")
COMFYUI_URL = os.getenv("COMFYUI_URL", "http://127.0.0.1:8188")
VENV_PYTHON = f"{COMFYUI_DIR}/venv/bin/python"
OUTPUT_DIR = f"{COMFYUI_DIR}/output"

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

comfyui_process = None


# ========== Server Management ==========


def is_server_running() -> bool:
    try:
        r = requests.get(f"{COMFYUI_URL}/system_stats", timeout=3)
        return r.status_code == 200
    except:
        return False


def start_server() -> bool:
    global comfyui_process
    if is_server_running():
        return True
    env = os.environ.copy()
    env["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"
    env["PYTORCH_MPS_HIGH_WATERMARK_RATIO"] = "0.0"
    comfyui_process = subprocess.Popen(
        [VENV_PYTHON, "main.py", "--force-fp32", "--lowvram"],
        cwd=COMFYUI_DIR,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(60):
        time.sleep(2)
        if is_server_running():
            return True
    return False


def stop_server():
    global comfyui_process
    subprocess.run(["pkill", "-f", "ComfyUI/main.py"], capture_output=True)
    if comfyui_process:
        try:
            comfyui_process.terminate()
            comfyui_process.wait(timeout=10)
        except:
            comfyui_process.kill()
        comfyui_process = None
    time.sleep(2)


# ========== Scene Generator ==========

SCENE_TEMPLATES = {
    "dragon": [
        "Extreme wide shot, a massive dragon sleeping on a mountain of gold coins inside a dark cave, volumetric light rays through cracks, cinematic, highly detailed scales, 4k",
        "Medium shot, the dragon opens its glowing amber eyes, smoke rising from its nostrils, dramatic lighting, particles floating in air, cinematic slow motion",
        "Dynamic low angle shot, the dragon spreads its enormous wings and takes flight, rocks crumbling, dust explosion, epic scale, motion blur, cinematic",
        "Aerial tracking shot, the dragon soaring through storm clouds, lightning illuminating its silhouette, rain drops, god rays breaking through clouds, breathtaking",
    ],
    "samurai": [
        "Wide establishing shot, a lone samurai walking through a field of tall golden grass at sunset, mountains in background, wind blowing, cinematic color grading, 4k",
        "Close-up shot, samurai's face half-shadowed, cherry blossom petals falling slowly around him, intense determined eyes, shallow depth of field, cinematic",
        "Medium shot, samurai drawing his katana in one fluid motion, blade reflecting the orange sunset light, grass swaying, time seems to slow, dramatic",
        "Wide shot from behind, samurai standing at cliff edge overlooking a vast valley with fog, sunset painting sky orange and purple, wind blowing his cloak, epic composition",
    ],
    "cyberpunk": [
        "Establishing wide shot, a massive cyberpunk city at night, towering neon-lit skyscrapers, holographic advertisements floating in air, flying cars, rain-soaked streets reflecting lights, 4k",
        "Street level tracking shot, camera moving through a crowded neon-lit alley, diverse people with cybernetic implants, steam rising from grates, puddles reflecting neon signs, cinematic",
        "Medium shot, a hooded figure standing on a rooftop ledge, looking down at the glowing city below, wind blowing coat, holographic billboards in background, dramatic composition",
        "Drone shot pulling away, revealing the full scale of the endless cyberpunk metropolis stretching to the horizon, layers of elevated highways, thousands of lights, breathtaking night cityscape",
    ],
    "ocean": [
        "Underwater wide shot, sunlight filtering through crystal clear turquoise ocean water, schools of colorful tropical fish swimming, coral reef below, light rays dancing, peaceful, 4k",
        "Close-up, a majestic sea turtle gliding gracefully through the water, sunlight dappling its shell, small fish following, bubbles rising, serene slow motion, cinematic",
        "Wide shot, massive humpback whale breaching the ocean surface in slow motion, water exploding upward, golden hour sunlight, dramatic scale, breathtaking nature cinematography",
        "Aerial top-down shot, turquoise ocean waves crashing on pristine white sand beach, palm tree shadows, gradient of deep blue to crystal clear water, paradise, stunning",
    ],
    "space": [
        "Wide shot, an astronaut floating in the void of space, Earth glowing blue and white below, stars everywhere, sun creating a lens flare on helmet visor, serene, 4k",
        "Close-up of astronaut's helmet visor, Earth reflected in the glass, stars visible, breathing fog inside helmet, intimate moment of wonder, cinematic shallow depth of field",
        "Wide tracking shot, astronaut drifting alongside a massive space station, solar panels catching sunlight, Earth rotating slowly below, sense of scale and isolation, cinematic",
        "POV shot from astronaut looking down at Earth, aurora borealis glowing green below, city lights visible at night side, curve of the planet, thin atmosphere line, awe-inspiring",
    ],
    "anime": [
        "Wide shot, a cute anime girl with flowing pink hair standing in a magical forest, giant glowing mushrooms, fireflies everywhere, soft magical light, Studio Ghibli style, vibrant colors, 4k",
        "Medium shot, the anime girl reaching out to touch a glowing butterfly, sparkles trailing from her fingers, wonder in her large expressive eyes, cherry blossoms falling, dreamy atmosphere",
        "Dynamic shot, the girl running joyfully through the enchanted forest, hair and dress flowing behind her, magical particles swirling around, colorful flowers blooming as she passes, whimsical",
        "Wide establishing shot, the girl sitting on a giant mushroom overlooking a magical valley, floating islands in sky, waterfalls of light, two moons in colorful sunset sky, breathtaking fantasy landscape",
    ],
}


def get_scenes_for_topic(topic: str) -> list[str]:
    """Match topic to scene templates or use topic as direct prompts."""
    topic_lower = topic.lower()
    for key, scenes in SCENE_TEMPLATES.items():
        if key in topic_lower:
            return scenes
    # Default: create 4 variations from the user's topic
    base = topic.strip()
    return [
        f"Cinematic wide establishing shot, {base}, dramatic lighting, highly detailed, 4k, professional cinematography",
        f"Medium close-up shot, {base}, shallow depth of field, golden hour lighting, cinematic color grading, detailed textures",
        f"Dynamic tracking shot, {base}, camera slowly moving forward, volumetric light, atmospheric, cinematic slow motion",
        f"Epic wide shot pulling away to reveal full scene, {base}, breathtaking composition, dramatic sky, cinematic masterpiece",
    ]


# ========== Video Generation ==========


def build_workflow(
    prompt: str, num_frames: int = 81, steps: int = 20, prefix: str = "tg_video"
) -> dict:
    return {
        "1": {
            "class_type": "LoadWanVideoT5TextEncoder",
            "inputs": {
                "model_name": "umt5-xxl/models_t5_umt5-xxl-enc-bf16.pth",
                "precision": "bf16",
                "load_device": "offload_device",
            },
        },
        "2": {
            "class_type": "WanVideoTextEncode",
            "inputs": {
                "positive_prompt": prompt,
                "negative_prompt": "blurry, low quality, distorted, watermark, text, ugly, deformed, static, still image, jpeg artifacts, bad anatomy",
                "t5": ["1", 0],
                "force_offload": True,
                "device": "cpu",
            },
        },
        "3": {
            "class_type": "WanVideoModelLoader",
            "inputs": {
                "model": "Wan2.1-T2V-1.3B/diffusion_pytorch_model.safetensors",
                "base_precision": "fp32",
                "quantization": "disabled",
                "load_device": "offload_device",
                "attention_mode": "sdpa",
            },
        },
        "4": {
            "class_type": "WanVideoEmptyEmbeds",
            "inputs": {"width": 272, "height": 480, "num_frames": num_frames},
        },
        "5": {
            "class_type": "WanVideoSampler",
            "inputs": {
                "model": ["3", 0],
                "image_embeds": ["4", 0],
                "text_embeds": ["2", 0],
                "steps": steps,
                "cfg": 6.0,
                "shift": 5.0,
                "seed": int(time.time() * 1000) % (2**32),
                "force_offload": True,
                "scheduler": "euler",
                "riflex_freq_index": 0,
                "denoise_strength": 1.0,
                "rope_function": "comfy_chunked",
            },
        },
        "6": {
            "class_type": "WanVideoVAELoader",
            "inputs": {"model_name": "wan/Wan2.1_VAE.pth", "precision": "fp32"},
        },
        "7": {
            "class_type": "WanVideoDecode",
            "inputs": {
                "vae": ["6", 0],
                "samples": ["5", 0],
                "enable_vae_tiling": True,
                "tile_x": 272,
                "tile_y": 272,
                "tile_stride_x": 144,
                "tile_stride_y": 128,
            },
        },
        "8": {
            "class_type": "VHS_VideoCombine",
            "inputs": {
                "images": ["7", 0],
                "frame_rate": 16,
                "loop_count": 0,
                "filename_prefix": prefix,
                "format": "video/h264-mp4",
                "pingpong": False,
                "save_output": True,
                "pix_fmt": "yuv420p",
                "crf": 19,
                "save_metadata": True,
                "trim_to_audio": False,
            },
        },
    }


def submit_and_wait(
    prompt: str, num_frames: int = 81, steps: int = 20, prefix: str = "tg_video",
    progress_callback=None,
) -> str | None:
    workflow = build_workflow(prompt, num_frames, steps, prefix)
    existing = set(glob.glob(f"{OUTPUT_DIR}/{prefix}_*.mp4"))
    try:
        resp = requests.post(f"{COMFYUI_URL}/prompt", json={"prompt": workflow}, timeout=30)
    except Exception as e:
        logger.error(f"Failed to submit workflow: {e}")
        return None
    result = resp.json()
    if "prompt_id" not in result:
        logger.error(f"Submit failed: {result}")
        return None
    logger.info(f"Submitted prompt: {result['prompt_id']}")
    start_time = time.time()
    last_progress = start_time
    for _ in range(720):
        time.sleep(5)
        try:
            elapsed = time.time() - start_time
            elapsed_min = int(elapsed // 60)
            elapsed_sec = int(elapsed % 60)

            if progress_callback and (time.time() - last_progress) >= 60:
                last_progress = time.time()
                progress_callback(f"⏳ {elapsed_min}m{elapsed_sec:02d}s elapsed...")
            queue = requests.get(f"{COMFYUI_URL}/queue", timeout=5).json()
            running = len(queue.get("queue_running", []))
            pending = len(queue.get("queue_pending", []))
            if running == 0 and pending == 0:
                time.sleep(3)
                current = set(glob.glob(f"{OUTPUT_DIR}/{prefix}_*.mp4"))
                new_files = current - existing
                if new_files:
                    return max(new_files, key=os.path.getmtime)
                return None
        except:
            if not is_server_running():
                return None
            continue
    return None


def concat_videos(video_paths: list[str], output_path: str) -> bool:
    """Concatenate multiple MP4 files into one using ffmpeg."""
    if not video_paths:
        return False
    list_file = f"{OUTPUT_DIR}/_concat_list.txt"
    with open(list_file, "w") as f:
        for vp in video_paths:
            f.write(f"file '{vp}'\n")
    result = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            list_file,
            "-c",
            "copy",
            output_path,
        ],
        capture_output=True,
        timeout=60,
    )
    os.remove(list_file)
    return result.returncode == 0


# ========== Ensure Server ==========


async def ensure_server(update: Update) -> bool:
    if is_server_running():
        return True
    await update.message.reply_text("⏳ Server chưa bật. Đang khởi động (~30s)...")
    loop = asyncio.get_event_loop()
    ok = await loop.run_in_executor(None, start_server)
    if not ok:
        await update.message.reply_text("❌ Không thể khởi động server.")
        return False
    await update.message.reply_text("✅ Server sẵn sàng!")
    return True


# ========== Telegram Handlers ==========


async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("⏳ Đang khởi động ComfyUI server...")
    loop = asyncio.get_event_loop()
    ok = await loop.run_in_executor(None, start_server)
    if ok:
        await update.message.reply_text(
            "✅ Server đã sẵn sàng!\n\n"
            "📝 Các lệnh:\n"
            "/gen <prompt> - Tạo 1 clip ~5 giây\n"
            "/short <chủ đề> - Tạo video TikTok ~20 giây\n"
            "/stop - Tắt server khi xong"
        )
    else:
        await update.message.reply_text("❌ Không thể khởi động server.")


async def cmd_stop(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("⏳ Đang tắt ComfyUI server...")
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, stop_server)
    await update.message.reply_text("🔴 Server đã tắt. RAM đã được giải phóng.")


async def cmd_status(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if is_server_running():
        try:
            stats = requests.get(f"{COMFYUI_URL}/system_stats", timeout=3).json()
            dev = stats["devices"][0]
            ram_free = round(stats["system"]["ram_free"] / 1e9, 1)
            await update.message.reply_text(
                f"🟢 Server ĐANG CHẠY\n"
                f"├ Device: {dev['type']}\n"
                f"├ VRAM: {round(dev['vram_total'] / 1e9, 1)} GB\n"
                f"└ RAM free: {ram_free} GB"
            )
        except:
            await update.message.reply_text("🟡 Server đang chạy nhưng không phản hồi.")
    else:
        await update.message.reply_text("🔴 Server đang TẮT.\nDùng /start để bật.")


async def cmd_gen(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Sinh 1 clip ~5 giây (81 frames)."""
    if not ctx.args:
        await update.message.reply_text(
            "⚠️ Cần nhập prompt!\n\n"
            "Ví dụ:\n"
            "/gen A massive dragon flying through storm clouds, lightning illuminating its scales, epic cinematic shot"
        )
        return
    if not await ensure_server(update):
        return
    prompt = " ".join(ctx.args)
    await update.message.reply_text(
        f"🎬 Đang tạo video...\n"
        f"├ Prompt: {prompt[:120]}\n"
        f"├ 81 frames (~5 giây) | 272x480 (TikTok 9:16)\n"
        f"├ 20 steps, scheduler: euler\n"
        f"└ ⏱ Ước tính: 20-40 phút\n\n"
        f"📊 Sẽ cập nhật tiến độ mỗi phút."
    )

    progress_msgs = []

    def on_progress(msg: str):
        progress_msgs.append(msg)
    loop = asyncio.get_event_loop()
    executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    future = loop.run_in_executor(
        executor, submit_and_wait, prompt, 81, 20, "tg_clip", on_progress
    )

    # Poll for progress messages while generation runs
    while not future.done():
        await asyncio.sleep(5)
        while progress_msgs:
            msg = progress_msgs.pop(0)
            await update.message.reply_text(msg)

    video_path = await future
    # Flush remaining progress messages
    while progress_msgs:
        msg = progress_msgs.pop(0)
        await update.message.reply_text(msg)
    if video_path and os.path.exists(video_path):
        size_mb = round(os.path.getsize(video_path) / 1e6, 1)
        await update.message.reply_text(f"✅ Video xong! ({size_mb} MB)")
        with open(video_path, "rb") as vf:
            await update.message.reply_video(
                video=vf,
                caption=f"🎬 {prompt[:200]}",
                read_timeout=120,
                write_timeout=120,
            )
    else:
        await update.message.reply_text(
            "❌ Tạo video thất bại. Thử /start rồi /gen lại."
        )


async def cmd_short(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Sinh video TikTok ~20 giây (4 cảnh x 5 giây, ghép lại)."""
    if not ctx.args:
        await update.message.reply_text(
            "⚠️ Cần nhập chủ đề!\n\n"
            "🎯 Chủ đề có sẵn (prompt tối ưu):\n"
            "• /short dragon\n"
            "• /short samurai\n"
            "• /short cyberpunk\n"
            "• /short ocean\n"
            "• /short space\n"
            "• /short anime\n\n"
            "✏️ Hoặc tự viết:\n"
            "/short a knight fighting a giant monster in a dark forest"
        )
        return
    if not await ensure_server(update):
        return
    topic = " ".join(ctx.args)
    scenes = get_scenes_for_topic(topic)
    total_scenes = len(scenes)
    await update.message.reply_text(
        f'🎬 Tạo video TikTok: "{topic}"\n'
        f"├ {total_scenes} cảnh x ~5 giây = ~{total_scenes * 5} giây\n"
        f"├ Độ phân giải: 272x480 (TikTok 9:16)\n"
        f"└ ⏱ Ước tính: {total_scenes * 25}-{total_scenes * 40} phút\n\n"
        f"📊 Sẽ cập nhật tiến độ mỗi phút cho mỗi cảnh."
    )
    loop = asyncio.get_event_loop()
    executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    clip_paths = []

    for i, scene_prompt in enumerate(scenes):
        scene_num = i + 1
        await update.message.reply_text(
            f"🎬 Cảnh {scene_num}/{total_scenes}...\n└ {scene_prompt[:100]}..."
        )

        progress_msgs = []

        def on_progress(msg: str, sn=scene_num, ts=total_scenes):
            progress_msgs.append(f"[Cảnh {sn}/{ts}] {msg}")
        prefix = f"tg_short_s{scene_num}"
        future = loop.run_in_executor(
            executor, submit_and_wait, scene_prompt, 81, 20, prefix, on_progress
        )

        while not future.done():
            await asyncio.sleep(5)
            while progress_msgs:
                msg = progress_msgs.pop(0)
                await update.message.reply_text(msg)

        video_path = await future
        while progress_msgs:
            msg = progress_msgs.pop(0)
            await update.message.reply_text(msg)
        if video_path and os.path.exists(video_path):
            clip_paths.append(video_path)
            await update.message.reply_text(f"✅ Cảnh {scene_num}/{total_scenes} xong!")
        else:
            await update.message.reply_text(
                f"⚠️ Cảnh {scene_num} thất bại, bỏ qua.\nTiếp tục cảnh tiếp theo..."
            )
    if not clip_paths:
        await update.message.reply_text(
            "❌ Không tạo được cảnh nào. Thử /start rồi /short lại."
        )
        return
    # Concatenate all clips
    final_path = f"{OUTPUT_DIR}/tg_final_{int(time.time())}.mp4"
    await update.message.reply_text(
        f"🔗 Đang ghép {len(clip_paths)} cảnh thành 1 video..."
    )

    ok = await loop.run_in_executor(None, concat_videos, clip_paths, final_path)
    if ok and os.path.exists(final_path):
        size_mb = round(os.path.getsize(final_path) / 1e6, 1)
        await update.message.reply_text(f"✅ Video TikTok hoàn thành! ({size_mb} MB)")
        with open(final_path, "rb") as vf:
            await update.message.reply_video(
                video=vf,
                caption=f"🎬 TikTok Short: {topic[:150]}\n🎞 {len(clip_paths)} cảnh | ~{len(clip_paths) * 5}s",
                read_timeout=120,
                write_timeout=120,
            )
    else:
        # Send individual clips if concat fails
        await update.message.reply_text("⚠️ Ghép video lỗi. Gửi từng clip riêng lẻ:")
        for i, cp in enumerate(clip_paths):
            with open(cp, "rb") as vf:
                await update.message.reply_video(
                    video=vf,
                    caption=f"Cảnh {i + 1}/{len(clip_paths)}",
                    read_timeout=120,
                    write_timeout=120,
                )


async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎬 Video AI Bot\n\n"
        "⚡ Lệnh cơ bản:\n"
        "/start - Bật server\n"
        "/stop  - Tắt server (giải phóng RAM)\n"
        "/status - Kiểm tra trạng thái\n\n"
        "🎥 Tạo video:\n"
        "/gen <prompt> - 1 clip ~5 giây\n"
        "/short <chủ đề> - Video TikTok ~20 giây\n\n"
        "🎯 Chủ đề /short có sẵn:\n"
        "dragon, samurai, cyberpunk, ocean, space, anime\n\n"
        "💡 Tips:\n"
        "• Prompt tiếng Anh cho chất lượng tốt nhất\n"
        "• Prompt chi tiết = video đẹp hơn\n"
        "• /gen mất ~25 phút, /short mất ~2 tiếng\n"
        "• Dùng /stop khi xong để tiết kiệm RAM"
    )


# ========== Main ==========


def main():
    if not TOKEN:
        print("ERROR: TELEGRAM_BOT_TOKEN not set in .env")
        sys.exit(1)

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("stop", cmd_stop))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("gen", cmd_gen))
    app.add_handler(CommandHandler("short", cmd_short))
    app.add_handler(CommandHandler("help", cmd_help))

    logger.info("Bot started. Waiting for commands...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
