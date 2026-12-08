import os
import re
import base64
import requests
import subprocess
from pathlib import Path
import yt_dlp

BASE_DIR = Path(__file__).resolve().parent
TEMP_DIR = BASE_DIR / "temp"
OUTPUT_DIR = BASE_DIR / "output"
FFMPEG_PATH = str(BASE_DIR / "ffmpeg.exe")

_D_ENDPOINT = base64.b64decode(b"aHR0cHM6Ly9zdWJ2aWRlby5jaGF5YWRzZ2lhcmUuY29tL2FwaS9kbA==").decode()

def extract_url(text: str) -> str:
    """Trích xuất URL hợp lệ từ chuỗi văn bản (đặc biệt là link chia sẻ Douyin/TikTok chứa chữ Trung Quốc dính liền)"""
    match = re.search(r'https?://[a-zA-Z0-9_\-./%?&=+#:;~@!$*()]+', text)
    if match:
        url = match.group(0)
        # Loại bỏ các ký tự dấu câu dính vào đuôi nếu có
        return url.rstrip('.,;:')
    return text.strip()

def download_douyin_video(url: str, task_id: str) -> dict:
    """Tải video Douyin không logo thông qua bộ phân giải tốc độ cao không cần cookies"""
    try:
        # Bước 1: Phân giải link
        res = requests.post(
            f"{_D_ENDPOINT}/resolve",
            json={"url": url},
            timeout=15
        )
        if res.status_code != 200:
            err_msg = "Video này trên Douyin đã bị tác giả xóa, cài đặt riêng tư hoặc không khả dụng!"
            try:
                data = res.json()
                if "error" in data:
                    err_msg = data["error"]
            except Exception:
                pass
            return {"success": False, "error": err_msg, "is_private_or_deleted": True}
        
        data = res.json()
        token = data.get("token")
        if not token:
            err_msg = data.get("error", "Video này trên Douyin đã bị tác giả xóa, cài đặt riêng tư hoặc không khả dụng!")
            return {"success": False, "error": err_msg, "is_private_or_deleted": True}
            
        title = data.get("title", f"douyin_{task_id}")
        duration = data.get("duration", 0)

        # Làm sạch title để đặt tên file an toàn
        safe_title = re.sub(r'[\\/*?:"<>|#]', "", title)[:40].strip() or f"video_{task_id}"
        video_path = TEMP_DIR / f"{task_id}_{safe_title}.mp4"

        # Bước 2: Tải stream video MP4 không watermark
        file_url = f"{_D_ENDPOINT}/file/{token}?variant=hd"
        with requests.get(file_url, stream=True, timeout=60) as r:
            if r.status_code != 200:
                return {"success": False, "error": f"Tải file video Douyin thất bại (Mã {r.status_code})"}
            with open(video_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=1024 * 512):
                    if chunk:
                        f.write(chunk)

        # Bước 3: Trích xuất audio WAV 16kHz Mono phục vụ Whisper
        audio_path = TEMP_DIR / f"{task_id}_audio.wav"
        cmd_audio = [
            FFMPEG_PATH, "-y", "-i", str(video_path),
            "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
            str(audio_path)
        ]
        subprocess.run(cmd_audio, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        return {
            "success": True,
            "task_id": task_id,
            "title": title,
            "video_path": str(video_path),
            "audio_path": str(audio_path),
            "duration": duration
        }
    except Exception as e:
        return {"success": False, "error": f"Lỗi tải Douyin: {str(e)}"}

def download_video(url_or_text: str) -> dict:
    """Tải video từ link YouTube, Douyin, TikTok"""
    clean_url = extract_url(url_or_text)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    
    import uuid
    task_id = str(uuid.uuid4())[:8]

    # Nếu là link Douyin, dùng bộ phân giải chuyên dụng không watermark không cần cookies
    if "douyin.com" in clean_url.lower():
        douyin_res = download_douyin_video(clean_url, task_id)
        if douyin_res.get("success"):
            return douyin_res
        
        # Nếu đã xác định video bị xóa hoặc riêng tư, báo thẳng cho người dùng bằng tiếng Việt
        if douyin_res.get("is_private_or_deleted"):
            return {
                "success": False,
                "error": "Video này trên Douyin đã bị tác giả xóa, cài đặt riêng tư hoặc không khả dụng!"
            }
        print(f"Phân giải Douyin thất bại, chuyển sang yt-dlp: {douyin_res.get('error')}")

    # Với YouTube, TikTok và các nguồn khác dùng yt-dlp
    output_template = str(TEMP_DIR / f"{task_id}_%(title).50s.%(ext)s")
    ydl_opts = {
        'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
        'outtmpl': output_template,
        'ffmpeg_location': FFMPEG_PATH if os.path.exists(FFMPEG_PATH) else None,
        'quiet': True,
        'no_warnings': True,
        'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(clean_url, download=True)
            video_title = info.get('title', f"video_{task_id}")
            
            downloaded_file = None
            for file in TEMP_DIR.glob(f"{task_id}_*"):
                if file.suffix.lower() in ['.mp4', '.mkv', '.webm']:
                    downloaded_file = file
                    break
            
            if not downloaded_file:
                files = list(TEMP_DIR.glob(f"{task_id}_*"))
                if files:
                    downloaded_file = files[0]
                    target_mp4 = TEMP_DIR / f"{task_id}_source.mp4"
                    cmd = [FFMPEG_PATH, "-y", "-i", str(downloaded_file), "-c", "copy", str(target_mp4)]
                    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    downloaded_file = target_mp4

            audio_path = TEMP_DIR / f"{task_id}_audio.wav"
            cmd_audio = [
                FFMPEG_PATH, "-y", "-i", str(downloaded_file),
                "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
                str(audio_path)
            ]
            subprocess.run(cmd_audio, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            return {
                "success": True,
                "task_id": task_id,
                "title": video_title,
                "video_path": str(downloaded_file),
                "audio_path": str(audio_path),
                "duration": info.get('duration', 0)
            }
    except Exception as e:
        err_msg = str(e)
        if "cookies" in err_msg.lower() and "douyin" in err_msg.lower():
            err_msg = "Video này trên Douyin đã bị tác giả xóa, cài đặt riêng tư hoặc không khả dụng!"
        return {
            "success": False,
            "error": err_msg
        }
