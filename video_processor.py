import os
import subprocess
from pathlib import Path
from datetime import timedelta
from license_manager import is_activated

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
FFMPEG_PATH = str(BASE_DIR / "ffmpeg.exe")

def format_timestamp(seconds: float) -> str:
    """Đổi giây sang định dạng SRT: HH:MM:SS,mmm"""
    td = timedelta(seconds=seconds)
    total_seconds = int(td.total_seconds())
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    secs = total_seconds % 60
    millis = int((seconds - int(seconds)) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

def generate_srt_file(segments: list, output_srt_path: str):
    """Tạo tệp phụ đề .SRT chuẩn từ danh sách segments"""
    with open(output_srt_path, "w", encoding="utf-8") as f:
        for idx, seg in enumerate(segments, start=1):
            start_str = format_timestamp(seg.get("start", 0))
            end_str = format_timestamp(seg.get("end", 0))
            text = seg.get("translated_text", seg.get("text", "")).strip()
            
            f.write(f"{idx}\n")
            f.write(f"{start_str} --> {end_str}\n")
            f.write(f"{text}\n\n")

def process_final_video(
    video_path: str,
    segments: list,
    dubbed_audio_path: str = None,
    burn_sub: bool = True,
    bgm_volume: float = 0.15,
    margin_v: int = 25,
    cover_bg: bool = True,
    task_id: str = "output"
) -> dict:
    """
    Kết xuất video hoàn thiện:
    1. Sinh file SRT
    2. Hạ âm thanh gốc (BGM) xuống mức chỉ định và trộn với giọng lồng tiếng (Ducking)
    3. Gắn phụ đề (nếu bật burn_sub) với vị trí MarginV và hộp che linh hoạt
    """
    if not is_activated():
        return {"success": False, "error": "Bản quyền không hợp lệ! Vui lòng kích hoạt phần mềm."}

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    srt_path = str(OUTPUT_DIR / f"{task_id}_subtitles.srt")
    generate_srt_file(segments, srt_path)

    final_video_path = str(OUTPUT_DIR / f"{task_id}_final.mp4")

    # Chuẩn bị lệnh FFmpeg
    cmd = [FFMPEG_PATH, "-y", "-i", video_path]
    filter_complex = []

    # Xử lý âm thanh
    if dubbed_audio_path and os.path.exists(dubbed_audio_path):
        cmd.extend(["-i", dubbed_audio_path])
        # [0:a] là âm thanh gốc (hạ còn bgm_volume), [1:a] là giọng AI lồng tiếng
        filter_complex.append(
            f"[0:a]volume={bgm_volume},aformat=sample_rates=44100:channel_layouts=stereo[a_bgm];"
            f"[1:a]volume=1.3,aformat=sample_rates=44100:channel_layouts=stereo[a_dub];"
            f"[a_bgm][a_dub]amix=inputs=2:duration=first:dropout_transition=2[aout]"
        )
        audio_map = ["-map", "[aout]"]
    else:
        audio_map = ["-map", "0:a?"]

    # Xử lý video & phụ đề
    video_filters = []
    if burn_sub:
        # Đường dẫn cho filter subtitles trong ffmpeg cần định dạng an toàn
        safe_srt_path = srt_path.replace("\\", "/").replace(":", "\\:")
        if cover_bg:
            # Hộp đen bao quanh (BorderStyle=3) che sạch chữ gốc phía dưới
            style = f"Fontname=Arial,Fontsize=19,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=3,Outline=6,Shadow=0,MarginV={margin_v},Alignment=2"
        else:
            # Chữ viền nét tiêu chuẩn
            style = f"Fontname=Arial,Fontsize=19,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2.5,Shadow=1,MarginV={margin_v},Alignment=2"
        video_filters.append(f"subtitles='{safe_srt_path}':force_style='{style}'")

    if video_filters:
        filter_complex.append(f"[0:v]{','.join(video_filters)}[vout]")
        video_map = ["-map", "[vout]"]
    else:
        video_map = ["-map", "0:v"]

    if filter_complex:
        cmd.extend(["-filter_complex", ";".join(filter_complex)])
        cmd.extend(video_map)
        cmd.extend(audio_map)
    else:
        cmd.extend(["-c:v", "copy", "-c:a", "copy"])

    cmd.extend([
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        final_video_path
    ])

    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if os.path.exists(final_video_path) and os.path.getsize(final_video_path) > 0:
            return {
                "success": True,
                "video_url": f"/api/download/{task_id}_final.mp4",
                "srt_url": f"/api/download/{task_id}_subtitles.srt",
                "final_video_path": final_video_path,
                "srt_path": srt_path
            }
        else:
            return {
                "success": False,
                "error": f"FFmpeg render error: {proc.stderr[-500:] if proc.stderr else 'Unknown'}"
            }
    except Exception as e:
        return {"success": False, "error": str(e)}
