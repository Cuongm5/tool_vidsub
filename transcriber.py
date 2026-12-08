import os
import ctranslate2
from faster_whisper import WhisperModel

# Cache model instance để không phải load lại nhiều lần
_MODEL_CACHE = {}
_ACTIVE_DEVICE_INFO = None


def detect_hardware_profile() -> dict:
    """Tự động nhận diện phần cứng máy khách (GPU NVIDIA CUDA hoặc số luồng CPU thực tế)."""
    cpu_count = os.cpu_count() or 4
    recommended_threads = max(2, min(cpu_count, 16))
    cuda_count = 0
    try:
        cuda_count = ctranslate2.get_cuda_device_count()
    except Exception:
        cuda_count = 0

    return {
        "cpu_threads": recommended_threads,
        "logical_cores": cpu_count,
        "has_cuda": cuda_count > 0,
        "cuda_devices": cuda_count,
    }


def get_active_device_label() -> str:
    """Trả về nhãn phần cứng đang dùng để hiển thị trên giao diện."""
    if _ACTIVE_DEVICE_INFO:
        return _ACTIVE_DEVICE_INFO
    hw = detect_hardware_profile()
    if hw["has_cuda"]:
        return f"GPU CUDA / CPU {hw['logical_cores']} luồng"
    return f"CPU Local ({hw['logical_cores']} luồng)"


def get_whisper_model(model_size: str = "base"):
    global _ACTIVE_DEVICE_INFO
    if model_size not in _MODEL_CACHE:
        hw = detect_hardware_profile()
        loaded = None

        # Ưu tiên GPU NVIDIA nếu máy khách có sẵn thư viện CUDA hợp lệ
        if hw["has_cuda"]:
            for ctype in ("float16", "int8_float16"):
                try:
                    loaded = WhisperModel(
                        model_size,
                        device="cuda",
                        compute_type=ctype,
                    )
                    _ACTIVE_DEVICE_INFO = f"GPU NVIDIA ({ctype})"
                    print(f"[STT] Đã nạp model '{model_size}' trên GPU CUDA ({ctype})")
                    break
                except Exception as e:
                    print(f"[STT] Không thể chạy GPU ({ctype}), chuyển sang CPU: {e}")
                    loaded = None

        # Dự phòng / Mặc định: Chạy CPU tối ưu theo số luồng thực tế của máy
        if loaded is None:
            threads = hw["cpu_threads"]
            loaded = WhisperModel(
                model_size,
                device="cpu",
                compute_type="int8",
                cpu_threads=threads,
            )
            _ACTIVE_DEVICE_INFO = f"CPU Local ({threads}/{hw['logical_cores']} luồng)"
            print(f"[STT] Đã nạp model '{model_size}' trên CPU ({threads} luồng)")

        _MODEL_CACHE[model_size] = loaded
    return _MODEL_CACHE[model_size]


def transcribe_audio(audio_path: str, model_size: str = "base", language: str = None) -> dict:
    """
    Bóc băng file âm thanh bằng faster-whisper.
    Trả về: danh sách segments kèm timestamp (start, end) và ngôn ngữ nhận diện.
    """
    from license_manager import is_activated
    if not is_activated():
        return {"success": False, "error": "Bản quyền chưa được kích hoạt hoặc đã hết hạn!"}

    if not os.path.exists(audio_path):
        return {"success": False, "error": f"Audio file not found: {audio_path}"}

    try:
        model = get_whisper_model(model_size)
        segments_gen, info = model.transcribe(
            audio_path,
            language=language if language and language != "auto" else None,
            beam_size=5,
            vad_filter=False  # Không dùng VAD cắt âm để tránh bỏ sót câu nói ngoài trời hoặc có tạp âm/nhạc nền
        )

        segments = []
        seg_id = 1
        for segment in segments_gen:
            text = segment.text.strip()
            if text:
                segments.append({
                    "id": seg_id,
                    "start": round(segment.start, 2),
                    "end": round(segment.end, 2),
                    "text": text
                })
                seg_id += 1

        return {
            "success": True,
            "detected_language": info.language,
            "language_probability": round(info.language_probability, 2),
            "duration": round(info.duration, 2),
            "device": get_active_device_label(),
            "segments": segments
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }
