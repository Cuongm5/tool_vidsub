import asyncio
import os
import re
import subprocess
import urllib.parse
import requests
from pathlib import Path
import edge_tts
from pydub import AudioSegment
from pydub.silence import detect_leading_silence

BASE_DIR = Path(__file__).resolve().parent
TEMP_DIR = BASE_DIR / "temp"
MODELS_ROOT = BASE_DIR / "models" / "tts_local"
LOCAL_TTS_DIR = MODELS_ROOT / "v3nano"
CUSTOM_VOICES_DIR = MODELS_ROOT / "custom_voices"
FFMPEG_PATH = str(BASE_DIR / "ffmpeg.exe")

# Thiết lập đường dẫn ffmpeg cho pydub
AudioSegment.converter = FFMPEG_PATH
AudioSegment.ffprobe = str(BASE_DIR / "ffprobe.exe")

_NANO_REPO = "pnnbao-ump/VieNeu-TTS-v3-Nano"
_CORE_FILES = [
    "text_encoder.onnx",
    "duration_predictor.onnx",
    "vector_estimator.onnx",
    "codec_decoder.onnx",
    "config.json",
    "constants.npz",
]
_CLONE_FILES = [
    "speaker_encoder.onnx",
    "codec_encoder.onnx",
    "reference_encoder.onnx",
]
_OPTIONAL_CLONE_FILES = [
    "denoiser.onnx",
]

# Cache model TTS Local trong RAM để các lần render sau chạy tức thì
_LOCAL_TTS_ENGINE = None
_LOCAL_TTS_DIR_LOADED = None
_CLONE_EMBED_CACHE = {}

# Bản đồ giọng Edge-TTS Cloud (Nhẹ máy, tốc độ nhanh)
EDGE_VOICE_MAP = {
    "female": "vi-VN-HoaiMyNeural",
    "edge:female": "vi-VN-HoaiMyNeural",
    "male": "vi-VN-NamMinhNeural",
    "edge:male": "vi-VN-NamMinhNeural",
    "en_female": "en-US-JennyNeural",
    "edge:en_female": "en-US-JennyNeural",
    "en_male": "en-US-GuyNeural",
    "edge:en_male": "en-US-GuyNeural",
}

# Danh sách giọng Local CPU (VieNeu-TTS v3 Nano)
LOCAL_PRESET_VOICES = [
    {"id": "local:Minh Quân", "name": "Minh Quân (Nam miền Bắc - Tự nhiên)"},
    {"id": "local:Ái Hân", "name": "Ái Hân (Nữ miền Nam - Tin tức)"},
    {"id": "local:Adam", "name": "Adam (Nam miền Nam - Tự nhiên)"},
    {"id": "local:Mỹ Duyên", "name": "Mỹ Duyên (Nữ miền Bắc - Đọc truyện)"},
    {"id": "local:Anh Khôi", "name": "Anh Khôi (Nam miền Bắc - Kể chuyện)"},
    {"id": "local:Trúc Ly", "name": "Trúc Ly (Nữ miền Bắc - Tự nhiên)"},
    {"id": "local:Đức Trí", "name": "Đức Trí (Nam miền Bắc - Đọc truyện)"},
    {"id": "local:Hữu Quân", "name": "Hữu Quân (Nam miền Bắc - Tin tức)"},
    {"id": "local:Xuân Tiên", "name": "Xuân Tiên (Nữ miền Bắc - Tin tức)"},
    {"id": "local:Mai Anh", "name": "Mai Anh (Nữ miền Bắc - Tin tức)"},
    {"id": "local:Mạnh Dũng", "name": "Mạnh Dũng (Nam miền Bắc - Tự nhiên)"},
]


def resolve_local_tts_dir() -> Path:
    """Tìm thư mục chứa model Local TTS (ưu tiên models/tts_local/v3nano, hỗ trợ models/tts_local)."""
    if all((LOCAL_TTS_DIR / f).is_file() for f in _CORE_FILES):
        return LOCAL_TTS_DIR
    if all((MODELS_ROOT / f).is_file() for f in _CORE_FILES):
        return MODELS_ROOT
    return LOCAL_TTS_DIR


def get_local_tts_status() -> dict:
    """Kiểm tra trạng thái gói model Giọng Local (File 2) đã có trên máy hay chưa."""
    target_dir = resolve_local_tts_dir()
    missing_core = [f for f in _CORE_FILES if not (target_dir / f).is_file()]
    missing_clone = [f for f in _CLONE_FILES if not (target_dir / f).is_file()]

    custom_clips = []
    if CUSTOM_VOICES_DIR.is_dir():
        for p in sorted(CUSTOM_VOICES_DIR.iterdir()):
            if p.is_file() and p.suffix.lower() in (".wav", ".mp3", ".m4a", ".ogg", ".flac"):
                custom_clips.append(p.name)

    return {
        "installed": len(missing_core) == 0,
        "clone_ready": len(missing_core) == 0 and len(missing_clone) == 0,
        "model_dir": str(target_dir),
        "missing_core": missing_core,
        "missing_clone": missing_clone,
        "presets": LOCAL_PRESET_VOICES,
        "custom_clips": custom_clips,
    }


def download_local_tts_models(include_clone: bool = True) -> dict:
    """Tải gói model Giọng Local (File 2) về thư mục models/tts_local/v3nano."""
    from huggingface_hub import hf_hub_download

    LOCAL_TTS_DIR.mkdir(parents=True, exist_ok=True)
    files_to_fetch = list(_CORE_FILES)
    if include_clone:
        files_to_fetch.extend(_CLONE_FILES)
        files_to_fetch.extend(_OPTIONAL_CLONE_FILES)

    for fn in files_to_fetch:
        target_path = LOCAL_TTS_DIR / fn
        if target_path.is_file() and target_path.stat().st_size > 100:
            continue
        try:
            print(f"[LocalTTS] Đang tải {fn}...")
            hf_hub_download(
                repo_id=_NANO_REPO,
                filename=fn,
                repo_type="model",
                local_dir=str(LOCAL_TTS_DIR),
            )
        except Exception as e:
            if fn in _OPTIONAL_CLONE_FILES:
                print(f"[LocalTTS] Bỏ qua file tùy chọn {fn}: {e}")
            else:
                raise RuntimeError(f"Không thể tải {fn} từ HuggingFace: {e}")

    return get_local_tts_status()


def _get_local_tts_engine():
    """Nạp và giữ instance VieNeu-TTS v3 Nano (ONNX CPU) trong RAM."""
    global _LOCAL_TTS_ENGINE, _LOCAL_TTS_DIR_LOADED

    target_dir = resolve_local_tts_dir()
    missing = [f for f in _CORE_FILES if not (target_dir / f).is_file()]
    if missing:
        # Nếu khách chưa giải nén File 2 mà có mạng, tự tải tự động lần đầu
        print("[LocalTTS] Chưa thấy gói model Local, tiến hành tải tự động lần đầu...")
        download_local_tts_models(include_clone=True)
        target_dir = resolve_local_tts_dir()

    if _LOCAL_TTS_ENGINE is None or _LOCAL_TTS_DIR_LOADED != str(target_dir):
        from vieneu import Vieneu
        threads = min(max((os.cpu_count() or 4), 2), 8)
        print(f"[LocalTTS] Đang nạp mô hình VieNeu v3 Nano (CPU {threads} luồng) từ {target_dir}...")
        _LOCAL_TTS_ENGINE = Vieneu(
            mode="v3nano",
            onnx_dir=str(target_dir),
            threads=threads,
            steps=12,
            cfg=3.0,
        )
        _LOCAL_TTS_DIR_LOADED = str(target_dir)

    return _LOCAL_TTS_ENGINE


def trim_silence(sound: AudioSegment, silence_threshold: float = -40.0) -> AudioSegment:
    """Cắt bỏ khoảng lặng thừa đầu và cuối câu."""
    lead = detect_leading_silence(sound, silence_threshold=silence_threshold)
    tail = detect_leading_silence(sound.reverse(), silence_threshold=silence_threshold)
    if len(sound) > (lead + tail + 80):
        return sound[lead:len(sound) - tail]
    return sound


def normalize_piece_loudness(sound: AudioSegment, target_dbfs: float = -16.0) -> AudioSegment:
    """Chuẩn hóa âm lượng từng câu cho đồng đều xuyên suốt cả video."""
    try:
        if sound.dBFS == float("-inf") or sound.rms < 50:
            return sound
        diff = target_dbfs - sound.dBFS
        diff = max(-10.0, min(10.0, diff))
        return sound.apply_gain(diff)
    except Exception:
        return sound


def _clean_text_for_local_tts(text: str) -> str:
    """Làm sạch ký tự đặc biệt để mô hình TTS Local đọc mượt và đúng dấu câu."""
    t = re.sub(r"[*_#`~|<>\[\]{}]", " ", text or "")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def adjust_audio_speed(input_file: str, output_file: str, speed_factor: float):
    """Tăng tốc đoạn audio mượt mà bằng thuật toán WSOLA (atempo) giữ nguyên cao độ giọng đọc."""
    speed_factor = max(0.5, min(2.0, speed_factor))
    cmd = [
        FFMPEG_PATH, "-y", "-i", input_file,
        "-filter:a", f"atempo={speed_factor:.3f}",
        "-vn", output_file
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def fetch_google_tts(text: str, output_path: str, lang: str = "vi") -> bool:
    """Chỉ dùng khi người dùng chọn trực tiếp giọng Google TTS (không trộn lẫn vào Edge-TTS)."""
    try:
        url = f"https://translate.google.com/translate_tts?ie=UTF-8&q={urllib.parse.quote(text[:200])}&tl={lang}&client=tw-ob"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        r = requests.get(url, headers=headers, timeout=10)
        if r.status_code == 200 and len(r.content) > 500:
            with open(output_path, "wb") as f:
                f.write(r.content)
            return True
    except Exception as e:
        print(f"Lỗi Google TTS: {e}")
    return False


async def _gen_piece_edge(text: str, voice: str, rate_str: str, file_path: str, sem: asyncio.Semaphore) -> tuple:
    """Sinh 1 câu audio bằng Edge-TTS thuần túy (KHÔNG nhảy sang giọng hãng khác nếu lỗi)."""
    async with sem:
        delays = [0.5, 1.0, 1.5, 2.5, 3.5]
        last_err = None
        for attempt, wait_sec in enumerate(delays):
            try:
                kwargs = {}
                if rate_str:
                    kwargs["rate"] = rate_str
                communicate = edge_tts.Communicate(text, voice, **kwargs)
                await communicate.save(file_path)
                if os.path.exists(file_path) and os.path.getsize(file_path) > 400:
                    await asyncio.sleep(0.18)  # Giãn nhịp nhẹ để Microsoft không bóp băng thông
                    return True, None
            except Exception as e:
                last_err = str(e)
            await asyncio.sleep(wait_sec)
        return False, last_err or "Microsoft Edge-TTS không phản hồi"


def _gen_all_local_pieces(
    seg_jobs: list,
    local_voice_name: str,
    user_speed: float,
    ref_audio_path: str = None,
):
    """Sinh toàn bộ các đoạn thoại bằng TTS Local CPU (VieNeu-TTS v3 Nano) bảo đảm nhất quán 100%."""
    import soundfile as sf

    tts = _get_local_tts_engine()

    # Nếu dùng chế độ Clone giọng riêng: trích xuất đặc trưng 1 lần rồi dùng cho tất cả các câu
    resolved_voice = local_voice_name
    if local_voice_name == "__clone__":
        if not ref_audio_path or not os.path.exists(ref_audio_path):
            raise ValueError("Chế độ Clone giọng yêu cầu bạn tải lên 1 đoạn audio mẫu (5-15 giây).")
        status = get_local_tts_status()
        if not status["clone_ready"]:
            print("[LocalTTS] Đang tải thêm module Clone giọng...")
            download_local_tts_models(include_clone=True)
        st_stat = os.stat(ref_audio_path)
        cache_key = (str(ref_audio_path), st_stat.st_mtime_ns, st_stat.st_size)
        if cache_key in _CLONE_EMBED_CACHE:
            print(f"[LocalTTS] Dùng lại đặc trưng giọng mẫu đã cache: {Path(ref_audio_path).name}")
            spk, st = _CLONE_EMBED_CACHE[cache_key]
        else:
            print(f"[LocalTTS] Đang học giọng mẫu từ: {Path(ref_audio_path).name}")
            spk, st = tts.encode_reference(ref_audio_path, denoise=True)
            _CLONE_EMBED_CACHE[cache_key] = (spk, st)
        resolved_voice = {"speaker_emb": spk, "style": st}

    gen_speed = max(0.85, min(1.25, float(user_speed or 1.0)))

    for idx, seg_file, seg in seg_jobs:
        raw_text = seg.get("translated_text", "").strip()
        clean_text = _clean_text_for_local_tts(raw_text)
        if not clean_text:
            continue
        wav = tts.infer(clean_text, voice=resolved_voice, speed=gen_speed, apply_watermark=False)
        if wav is not None and len(wav) > 0:
            sf.write(seg_file, wav, tts.sample_rate, subtype="PCM_16")


async def generate_dubbed_audio(
    segments: list,
    voice_key: str = "female",
    speed: float = 1.0,
    total_duration_sec: float = 0.0,
    task_id: str = "task",
    ref_audio_path: str = None,
) -> tuple:
    """
    Sinh giọng đọc lồng tiếng nhất quán:
    - Edge-TTS (voice_key mặc định / edge:*): Chạy tuần tự chống nghẽn, CẤM nhảy chéo sang giọng Google.
    - Local TTS (local:*): Chạy offline hoàn toàn trên CPU bằng VieNeu-TTS v3 Nano, hỗ trợ Clone giọng.
    - Chuẩn hóa âm lượng từng câu + kiểm soát tốc độ atempo mượt mà tránh biến sắc thái giọng.
    """
    from license_manager import is_activated
    if not is_activated():
        raise PermissionError("Bản quyền chưa được kích hoạt hoặc đã hết hạn!")

    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    voice_key = (voice_key or "female").strip()
    is_local_tts = voice_key.startswith("local:")
    is_google_tts = voice_key.startswith("google:")

    total_len_ms = int(total_duration_sec * 1000) if total_duration_sec > 0 else 60000
    if segments:
        last_end = max(seg.get("end", 0) for seg in segments)
        total_len_ms = max(total_len_ms, int((last_end + 5) * 1000))

    base_track = AudioSegment.silent(duration=total_len_ms)
    user_speed = max(0.85, min(1.3, float(speed or 1.0)))

    seg_files = []
    seg_jobs = []
    ext = ".wav" if is_local_tts else ".mp3"

    for idx, seg in enumerate(segments):
        text = seg.get("translated_text", "").strip()
        if not text:
            seg_files.append((idx, None, seg))
            continue
        seg_file = str(TEMP_DIR / f"{task_id}_tts_{idx}{ext}")
        seg_files.append((idx, seg_file, seg))
        seg_jobs.append((idx, seg_file, seg))

    if seg_jobs:
        if is_local_tts:
            local_voice_name = voice_key.split(":", 1)[1].strip()
            if local_voice_name == "clone":
                local_voice_name = "__clone__"
            await asyncio.to_thread(
                _gen_all_local_pieces,
                seg_jobs,
                local_voice_name,
                user_speed,
                ref_audio_path,
            )
        elif is_google_tts:
            lang = voice_key.split(":", 1)[1].strip() or "vi"
            for _, seg_file, seg in seg_jobs:
                fetch_google_tts(seg.get("translated_text", "").strip(), seg_file, lang=lang)
        else:
            # Edge-TTS tuần tự (Semaphore=1) để giữ 100% cùng 1 giọng, không bao giờ fallback sang Google
            edge_voice = EDGE_VOICE_MAP.get(voice_key, "vi-VN-HoaiMyNeural")
            rate_percent = int((user_speed - 1.0) * 100)
            rate_str = f"{rate_percent:+d}%" if rate_percent != 0 else None
            sem = asyncio.Semaphore(1)

            tasks = [
                _gen_piece_edge(seg.get("translated_text", "").strip(), edge_voice, rate_str, seg_file, sem)
                for _, seg_file, seg in seg_jobs
            ]
            results = await asyncio.gather(*tasks)
            failed = [err for ok, err in results if not ok]
            if len(failed) == len(results) and results:
                raise RuntimeError(
                    f"Không thể kết nối máy chủ giọng Edge-TTS ({failed[0]}). "
                    "Vui lòng kiểm tra mạng hoặc chuyển sang mục 'Giọng Local Nhất Quán (Offline)'!"
                )
            elif failed:
                print(f"[Cảnh báo] Có {len(failed)}/{len(results)} câu Edge-TTS không sinh được dù đã thử lại 5 lần.")

    # Ghép âm thanh thông minh: Đồng bộ khung hình, chuẩn hóa âm lượng và giữ ổn định sắc thái giọng
    last_end_ms = 0
    synced_segments = []

    for idx, (i, seg_file, seg) in enumerate(seg_files):
        if seg_file and os.path.exists(seg_file) and os.path.getsize(seg_file) > 400:
            try:
                raw_audio = AudioSegment.from_file(seg_file)
                audio_piece = trim_silence(raw_audio)
                audio_piece = normalize_piece_loudness(audio_piece, target_dbfs=-16.0)
                piece_len_ms = len(audio_piece)

                seg_start_sec = seg.get("start", 0)
                seg_end_sec = seg.get("end", 0)
                ideal_start_ms = int(seg_start_sec * 1000)
                ideal_end_ms = int(seg_end_sec * 1000)

                if idx < len(seg_files) - 1:
                    next_ideal_start_ms = int(seg_files[idx + 1][2].get("start", seg_end_sec) * 1000)
                    target_end_ms = max(ideal_end_ms, next_ideal_start_ms - 20)
                else:
                    target_end_ms = ideal_end_ms

                actual_start_ms = ideal_start_ms if last_end_ms == 0 else max(ideal_start_ms, last_end_ms + 25)
                available_time_ms = max(350, target_end_ms - actual_start_ms)
                req_speed = piece_len_ms / available_time_ms

                # Với Local TTS đã gen sẵn theo user_speed; Edge-TTS cũng đã cài rate_str.
                # Chỉ tua nhẹ thêm tối đa 1.28x (thay vì 1.48x) để âm sắc giọng không bị méo khác nhau giữa các câu.
                if req_speed > 1.06:
                    extra_atempo = min(1.28, req_speed)
                    fast_file = str(TEMP_DIR / f"{task_id}_tts_fast_{i}.wav")
                    tmp_src = str(TEMP_DIR / f"{task_id}_tts_src_{i}.wav")
                    audio_piece.export(tmp_src, format="wav")
                    adjust_audio_speed(tmp_src, fast_file, extra_atempo)
                    if os.path.exists(fast_file) and os.path.getsize(fast_file) > 400:
                        audio_piece = AudioSegment.from_file(fast_file)
                        piece_len_ms = len(audio_piece)
                    for p in (fast_file, tmp_src):
                        try:
                            if os.path.exists(p):
                                os.remove(p)
                        except Exception:
                            pass

                actual_end_ms = actual_start_ms + piece_len_ms
                if actual_end_ms > len(base_track):
                    extra_ms = actual_end_ms - len(base_track) + 2000
                    base_track += AudioSegment.silent(duration=extra_ms)

                base_track = base_track.overlay(audio_piece, position=actual_start_ms)
                last_end_ms = actual_end_ms

                synced_segments.append({
                    "id": seg.get("id", i + 1),
                    "start": round(actual_start_ms / 1000.0, 3),
                    "end": round(actual_end_ms / 1000.0, 3),
                    "original_text": seg.get("original_text", ""),
                    "translated_text": seg.get("translated_text", "")
                })
            except Exception as e:
                print(f"Lỗi khi ghép audio đoạn {i}: {e}")
                synced_segments.append(seg)
            finally:
                try:
                    os.remove(seg_file)
                except Exception:
                    pass
        elif seg_file and os.path.exists(seg_file):
            try:
                os.remove(seg_file)
            except Exception:
                pass
            synced_segments.append(seg)
        else:
            synced_segments.append(seg)

    final_audio_path = str(TEMP_DIR / f"{task_id}_dubbed.wav")
    base_track.export(final_audio_path, format="wav")
    return final_audio_path, synced_segments
