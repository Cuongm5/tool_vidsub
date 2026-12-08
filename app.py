import asyncio
import os
import shutil
import uuid
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional

from downloader import download_video
from transcriber import transcribe_audio, detect_hardware_profile, get_active_device_label
from translator import (
    AI_PROVIDERS,
    translate_segments,
    translate_segments_with_meta,
    test_gemini_api_key,
    test_ai_api_key,
)
from tts_dubber import (
    CUSTOM_VOICES_DIR,
    generate_dubbed_audio,
    get_local_tts_status,
    download_local_tts_models,
)
from video_processor import process_final_video, generate_srt_file
from license_manager import is_activated, activate_with_master_key, get_license_info, check_cloud_license

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMP_DIR = BASE_DIR / "temp"
OUTPUT_DIR = BASE_DIR / "output"
FFMPEG_PATH = str(BASE_DIR / "ffmpeg.exe")

TEMP_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
CUSTOM_VOICES_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="VidSub AI Local", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_no_cache_headers(request, call_next):
    response = await call_next(request)
    if request.url.path.endswith((".js", ".html", ".css")) or request.url.path == "/":
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


# Phục vụ thư mục tệp tạm và output cho video player preview
app.mount("/temp", StaticFiles(directory=str(TEMP_DIR)), name="temp")
app.mount("/output", StaticFiles(directory=str(OUTPUT_DIR)), name="output")


class ResolveUrlRequest(BaseModel):
    url: str
    model_size: Optional[str] = "base"
    gemini_key: Optional[str] = None
    ai_provider: Optional[str] = "gemini"
    ai_base_url: Optional[str] = None
    ai_model: Optional[str] = None


class SegmentItem(BaseModel):
    id: int
    start: float
    end: float
    original_text: Optional[str] = ""
    translated_text: str


class RenderRequest(BaseModel):
    task_id: str
    segments: List[SegmentItem]
    voice: Optional[str] = "female"
    speed: Optional[float] = 1.0
    enable_dubbing: Optional[bool] = True
    burn_sub: Optional[bool] = True
    bgm_volume: Optional[float] = 0.15
    margin_v: Optional[int] = 25
    cover_bg: Optional[bool] = True
    ref_clip: Optional[str] = None


class TestGeminiRequest(BaseModel):
    key: str


class TestAiKeyRequest(BaseModel):
    provider: Optional[str] = "gemini"
    key: Optional[str] = ""
    base_url: Optional[str] = None
    model: Optional[str] = None


class ActivateLicenseRequest(BaseModel):
    key: str


class CleanupRequest(BaseModel):
    task_id: Optional[str] = None


# Lưu trữ phiên làm việc tạm
_TASKS = {}


@app.get("/api/system/info")
async def system_info_endpoint():
    """Trả về thông tin phần cứng, danh sách AI API và trạng thái gói Giọng Local."""
    return {
        "hardware": detect_hardware_profile(),
        "device_label": get_active_device_label(),
        "local_tts": get_local_tts_status(),
        "ai_providers": {
            k: {
                "name": v["name"],
                "type": v["type"],
                "is_free": v["is_free"],
                "base_url": v.get("base_url", ""),
                "default_models": v.get("default_models", []),
            }
            for k, v in AI_PROVIDERS.items()
        },
    }


@app.post("/api/tts/local/download")
async def download_local_tts_endpoint():
    """Tải gói model Giọng Local (File 2) về thư mục models/tts_local/v3nano."""
    if not is_activated():
        return JSONResponse(status_code=403, content={"success": False, "error": "Vui lòng kích hoạt bản quyền trước!"})
    try:
        status = await asyncio.to_thread(download_local_tts_models, True)
        return {"success": True, "local_tts": status}
    except Exception as e:
        return JSONResponse(status_code=500, content={"success": False, "error": str(e)})


@app.post("/api/tts/local/upload-ref")
async def upload_ref_voice(file: UploadFile = File(...)):
    """Lưu đoạn giọng mẫu (5-15 giây) vào thư mục custom_voices để clone giọng."""
    if not is_activated():
        return JSONResponse(status_code=403, content={"success": False, "error": "Vui lòng kích hoạt bản quyền trước!"})
    CUSTOM_VOICES_DIR.mkdir(parents=True, exist_ok=True)
    raw_name = Path(file.filename or "voice_sample.wav").name
    ext = Path(raw_name).suffix.lower()
    if ext not in (".wav", ".mp3", ".m4a", ".ogg", ".flac"):
        return JSONResponse(status_code=400, content={"success": False, "error": "Chỉ hỗ trợ tệp âm thanh (.wav, .mp3, .m4a, .ogg, .flac)"})
    safe_stem = "".join(c if c.isalnum() or c in "-_" else "_" for c in Path(raw_name).stem)[:40] or "sample"
    final_name = f"{safe_stem}_{uuid.uuid4().hex[:6]}{ext}"
    save_path = CUSTOM_VOICES_DIR / final_name
    with open(save_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    return {
        "success": True,
        "clip_name": final_name,
        "local_tts": get_local_tts_status(),
    }


@app.post("/api/ai/test")
async def test_ai_endpoint(req: TestAiKeyRequest):
    """Kiểm tra kết nối API Key cho Gemini, Groq, Cerebras, OpenRouter, DeepSeek, OpenAI."""
    return await asyncio.to_thread(
        test_ai_api_key,
        req.provider or "gemini",
        req.key or "",
        req.base_url,
        req.model,
    )


@app.post("/api/gemini/test")
async def test_gemini_endpoint(req: TestGeminiRequest):
    """Kiểm tra kết nối và tính hợp lệ của Gemini API Key (tương thích cũ)."""
    return await asyncio.to_thread(test_gemini_api_key, req.key)


@app.get("/api/license/status")
async def check_license_status():
    """Kiểm tra trạng thái bản quyền phần mềm"""
    return get_license_info()


@app.post("/api/license/refresh")
async def refresh_license_endpoint():
    """Làm mới và kiểm tra lại trạng thái bản quyền trực tuyến từ Google Sheets"""
    return check_cloud_license(force_online=True)


@app.post("/api/license/activate")
async def activate_license_endpoint(req: ActivateLicenseRequest):
    """Mở khóa bằng Master Key Quản trị viên"""
    res = activate_with_master_key(req.key)
    if not res.get("success"):
        return JSONResponse(status_code=400, content=res)
    return res


@app.post("/api/resolve")
async def resolve_video_url(req: ResolveUrlRequest):
    """Bước 1: Nhận link -> Tải video -> Bóc băng STT -> Dịch sang Tiếng Việt"""
    if not is_activated():
        return JSONResponse(status_code=403, content={"success": False, "error": "Vui lòng kích hoạt bản quyền trước khi sử dụng phần mềm!"})
    if not req.url or not req.url.strip():
        raise HTTPException(status_code=400, detail="Vui lòng cung cấp link video")

    dl_res = await asyncio.to_thread(download_video, req.url)
    if not dl_res.get("success"):
        return JSONResponse(status_code=400, content={"success": False, "error": f"Lỗi tải video: {dl_res.get('error')}"})

    task_id = dl_res["task_id"]
    video_path = dl_res["video_path"]
    audio_path = dl_res["audio_path"]
    duration = dl_res.get("duration", 0)

    # Bóc băng (tự động nhận GPU/CPU theo cấu hình máy)
    stt_res = await asyncio.to_thread(transcribe_audio, audio_path, req.model_size or "base")
    if not stt_res.get("success"):
        return JSONResponse(status_code=500, content={"success": False, "error": f"Lỗi bóc băng âm thanh: {stt_res.get('error')}"})

    raw_segments = stt_res.get("segments", [])
    detected_lang = stt_res.get("detected_language", "unknown")

    # Dịch thuật sang Tiếng Việt
    trans_meta = await asyncio.to_thread(
        translate_segments_with_meta,
        raw_segments,
        "vi",
        "auto",
        req.gemini_key,
        req.ai_provider or "gemini",
        req.ai_base_url,
        req.ai_model,
    )
    translated_segments = trans_meta.get("segments", [])

    _TASKS[task_id] = {
        "video_path": video_path,
        "audio_path": audio_path,
        "duration": duration,
        "title": dl_res.get("title", f"Video {task_id}"),
        "segments": translated_segments,
    }

    video_filename = Path(video_path).name
    return {
        "success": True,
        "task_id": task_id,
        "title": dl_res.get("title"),
        "duration": duration,
        "detected_language": detected_lang,
        "device": stt_res.get("device", get_active_device_label()),
        "preview_url": f"/temp/{video_filename}",
        "segments": translated_segments,
        "translation_engine": trans_meta.get("engine", "Google Translate"),
        "gemini_warning": trans_meta.get("warning"),
    }


@app.post("/api/upload")
async def upload_video_file(
    file: UploadFile = File(...),
    model_size: str = Form("base"),
    gemini_key: str = Form(None),
    ai_provider: str = Form("gemini"),
    ai_base_url: str = Form(None),
    ai_model: str = Form(None),
):
    """Tải trực tiếp video từ máy tính"""
    if not is_activated():
        return JSONResponse(status_code=403, content={"success": False, "error": "Vui lòng kích hoạt bản quyền trước khi sử dụng phần mềm!"})
    task_id = str(uuid.uuid4())[:8]
    ext = Path(file.filename).suffix or ".mp4"
    save_path = TEMP_DIR / f"{task_id}_upload{ext}"

    with open(save_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Trích xuất audio
    audio_path = TEMP_DIR / f"{task_id}_audio.wav"
    import subprocess
    cmd = [
        FFMPEG_PATH, "-y", "-i", str(save_path),
        "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
        str(audio_path)
    ]
    await asyncio.to_thread(subprocess.run, cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Bóc băng
    stt_res = await asyncio.to_thread(transcribe_audio, str(audio_path), model_size)
    if not stt_res.get("success"):
        return JSONResponse(status_code=500, content={"success": False, "error": stt_res.get("error")})

    raw_segments = stt_res.get("segments", [])
    trans_meta = await asyncio.to_thread(
        translate_segments_with_meta,
        raw_segments,
        "vi",
        "auto",
        gemini_key,
        ai_provider or "gemini",
        ai_base_url,
        ai_model,
    )
    translated_segments = trans_meta.get("segments", [])

    _TASKS[task_id] = {
        "video_path": str(save_path),
        "audio_path": str(audio_path),
        "duration": stt_res.get("duration", 0),
        "title": file.filename,
        "segments": translated_segments,
    }

    return {
        "success": True,
        "task_id": task_id,
        "title": file.filename,
        "duration": stt_res.get("duration", 0),
        "detected_language": stt_res.get("detected_language", "unknown"),
        "device": stt_res.get("device", get_active_device_label()),
        "preview_url": f"/temp/{save_path.name}",
        "segments": translated_segments,
        "translation_engine": trans_meta.get("engine", "Google Translate"),
        "gemini_warning": trans_meta.get("warning"),
    }


@app.post("/api/render")
async def render_video(req: RenderRequest):
    """Bước 2: Người dùng duyệt phụ đề -> Bấm Render -> Sinh giọng đọc + Ghép Video"""
    if not is_activated():
        return JSONResponse(status_code=403, content={"success": False, "error": "Vui lòng kích hoạt bản quyền trước khi sử dụng phần mềm!"})
    task_info = _TASKS.get(req.task_id)
    if not task_info:
        matching_videos = list(TEMP_DIR.glob(f"{req.task_id}_*.mp4")) + list(TEMP_DIR.glob(f"{req.task_id}_*.mkv"))
        if matching_videos:
            task_info = {
                "video_path": str(matching_videos[0]),
                "duration": 0,
                "segments": [],
            }
            _TASKS[req.task_id] = task_info
        else:
            return JSONResponse(status_code=404, content={"success": False, "error": "Không tìm thấy file video trong temp. Vui lòng bấm 'Phân tích & Dịch' lại."})

    video_path = task_info["video_path"]
    duration = task_info.get("duration", 0)
    segments_data = [s.dict() for s in req.segments]

    ref_audio_path = None
    if req.ref_clip:
        safe_clip = Path(req.ref_clip).name
        candidate_clip = CUSTOM_VOICES_DIR / safe_clip
        if candidate_clip.is_file():
            ref_audio_path = str(candidate_clip)

    dubbed_audio_path = None
    final_segments = segments_data
    if req.enable_dubbing:
        try:
            dubbed_audio_path, synced_segments = await generate_dubbed_audio(
                segments=segments_data,
                voice_key=req.voice or "female",
                speed=req.speed or 1.0,
                total_duration_sec=duration,
                task_id=req.task_id,
                ref_audio_path=ref_audio_path,
            )
            final_segments = synced_segments
        except Exception as e:
            return JSONResponse(status_code=500, content={"success": False, "error": str(e)})

    res = await asyncio.to_thread(
        process_final_video,
        video_path,
        final_segments,
        dubbed_audio_path,
        req.burn_sub if req.burn_sub is not None else True,
        req.bgm_volume if req.bgm_volume is not None else 0.15,
        req.margin_v if req.margin_v is not None else 25,
        req.cover_bg if req.cover_bg is not None else True,
        req.task_id,
    )

    if res.get("success"):
        return {
            "success": True,
            "video_url": res["video_url"],
            "srt_url": res["srt_url"],
            "task_id": req.task_id,
        }
    else:
        return JSONResponse(status_code=500, content={"success": False, "error": res.get("error")})


@app.post("/api/cleanup")
async def cleanup_task_files(req: CleanupRequest):
    """Giải phóng toàn bộ dung lượng bộ nhớ của video vừa xử lý xong hoặc dọn rác temp"""
    cleaned_count = 0
    cleaned_bytes = 0

    if req.task_id:
        tid = req.task_id.strip()
        _TASKS.pop(tid, None)
        for folder in (TEMP_DIR, OUTPUT_DIR):
            for file_path in folder.glob(f"{tid}_*"):
                try:
                    if file_path.is_file():
                        cleaned_bytes += file_path.stat().st_size
                        file_path.unlink(missing_ok=True)
                        cleaned_count += 1
                except Exception as e:
                    print(f"Không thể xóa {file_path}: {e}")

    import time
    now = time.time()
    for file_path in TEMP_DIR.glob("*"):
        try:
            if file_path.is_file() and (now - file_path.stat().st_mtime > 3600):
                file_path.unlink(missing_ok=True)
        except Exception:
            pass

    return {
        "success": True,
        "cleaned_files": cleaned_count,
        "freed_mb": round(cleaned_bytes / (1024 * 1024), 2),
    }


@app.get("/api/download/{filename}")
async def download_file(filename: str):
    """Tải tệp MP4 hoặc SRT thành phẩm"""
    filename = Path(filename).name
    target = OUTPUT_DIR / filename
    if not target.exists():
        target = TEMP_DIR / filename
    if not target.exists():
        raise HTTPException(status_code=404, detail="File không tồn tại")

    media_type = "video/mp4" if filename.endswith(".mp4") else "application/x-subrip"
    return FileResponse(path=str(target), filename=filename, media_type=media_type)


# Mount thư mục static cho giao diện web
app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=False)
