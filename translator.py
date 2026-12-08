import urllib.parse
import requests
import json
import time

# Cấu hình sẵn các nhà cung cấp AI (Miễn phí + Trả phí) theo chuẩn OpenAI-compatible & Gemini
AI_PROVIDERS = {
    "gemini": {
        "name": "Google Gemini AI",
        "type": "gemini",
        "is_free": True,
        "default_models": [
            "gemini-2.5-flash",
            "gemini-2.0-flash",
            "gemini-1.5-flash",
        ],
    },
    "groq": {
        "name": "Groq Cloud (Miễn phí, Siêu nhanh)",
        "type": "openai",
        "is_free": True,
        "base_url": "https://api.groq.com/openai/v1",
        "default_models": [
            "llama-3.3-70b-versatile",
            "qwen/qwen3-32b",
            "openai/gpt-oss-120b",
            "llama-3.1-8b-instant",
        ],
    },
    "cerebras": {
        "name": "Cerebras AI (Miễn phí 1M token/ngày)",
        "type": "openai",
        "is_free": True,
        "base_url": "https://api.cerebras.ai/v1",
        "default_models": [
            "qwen-3-32b",
            "llama-3.3-70b",
            "gpt-oss-120b",
        ],
    },
    "openrouter": {
        "name": "OpenRouter (Nhiều Model :free)",
        "type": "openai",
        "is_free": True,
        "base_url": "https://openrouter.ai/api/v1",
        "default_models": [
            "openrouter/free",
            "google/gemma-3-27b-it:free",
            "qwen/qwen3-30b-a3b:free",
            "meta-llama/llama-3.3-70b-instruct:free",
        ],
    },
    "deepseek": {
        "name": "DeepSeek API (Trả phí, Dịch Trung-Việt cực đỉnh)",
        "type": "openai",
        "is_free": False,
        "base_url": "https://api.deepseek.com/v1",
        "default_models": [
            "deepseek-chat",
        ],
    },
    "openai": {
        "name": "OpenAI ChatGPT API (Trả phí)",
        "type": "openai",
        "is_free": False,
        "base_url": "https://api.openai.com/v1",
        "default_models": [
            "gpt-4o-mini",
            "gpt-4.1-mini",
            "gpt-4o",
        ],
    },
    "custom": {
        "name": "API Tùy chỉnh / Ollama Local",
        "type": "openai",
        "is_free": True,
        "base_url": "http://127.0.0.1:11434/v1",
        "default_models": [
            "qwen2.5:7b",
        ],
    },
}


def translate_single_google(text: str, target_lang: str = "vi", source_lang: str = "auto") -> str:
    """Dịch một câu đơn lẻ trực tiếp qua Google Translate"""
    if not text or not text.strip():
        return ""
    try:
        url = f"https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl={source_lang}&tl={target_lang}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        res = requests.post(url, data={"q": text.strip()}, headers=headers, timeout=6)
        if res.status_code == 200:
            data = res.json()
            if isinstance(data, list) and data:
                val = data[0] if isinstance(data[0], str) else data[0][0]
                if val and str(val).strip():
                    return str(val).strip()
    except Exception:
        pass
    return translate_single_fallback(text, target_lang, source_lang)


def translate_single_fallback(text: str, target_lang: str = "vi", source_lang: str = "auto") -> str:
    """Dịch câu đơn dự phòng qua MyMemory"""
    if not text or not text.strip():
        return ""
    try:
        url = f"https://api.mymemory.translated.net/get?q={urllib.parse.quote(text)}&langpair={source_lang}|{target_lang}"
        r = requests.get(url, timeout=5)
        if r.status_code == 200:
            res = r.json().get("responseData", {}).get("translatedText", text)
            if res and res.strip():
                return res.strip()
    except Exception:
        pass
    return text


def translate_batch_google(lines: list, target_lang: str = "vi", source_lang: str = "auto") -> list:
    """Dịch danh sách câu bằng gom nhóm qua clients5 của Google, tự động bù đắp từng câu nếu thiếu dòng."""
    if not lines:
        return []

    results = []
    batch_size = 25

    for i in range(0, len(lines), batch_size):
        chunk = lines[i:i + batch_size]
        joined_text = "\n".join(chunk)

        chunk_results = []
        try:
            url = f"https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl={source_lang}&tl={target_lang}"
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
            res = requests.post(url, data={"q": joined_text}, headers=headers, timeout=12)

            if res.status_code == 200:
                data = res.json()
                translated_blob = ""
                if isinstance(data, list) and data:
                    if isinstance(data[0], str):
                        translated_blob = data[0]
                    elif isinstance(data[0], list) and data[0] and isinstance(data[0][0], str):
                        translated_blob = data[0][0]
                    else:
                        translated_blob = str(data[0])

                parsed_lines = [l.strip() for l in translated_blob.split("\n")]

                if len(parsed_lines) == len(chunk):
                    chunk_results = parsed_lines
                else:
                    for idx, c_text in enumerate(chunk):
                        if idx < len(parsed_lines) and parsed_lines[idx]:
                            chunk_results.append(parsed_lines[idx])
                        else:
                            chunk_results.append(translate_single_google(c_text, target_lang, source_lang))
            else:
                chunk_results = [translate_single_google(c, target_lang, source_lang) for c in chunk]
        except Exception as e:
            print(f"Lỗi batch translate chunk {i}: {e}")
            chunk_results = [translate_single_google(c, target_lang, source_lang) for c in chunk]

        for idx, trans_val in enumerate(chunk_results):
            if not trans_val or not trans_val.strip():
                chunk_results[idx] = translate_single_google(chunk[idx], target_lang, source_lang)

        results.extend(chunk_results)
        time.sleep(0.05)

    return results


def _discover_gemini_models(api_key: str) -> tuple:
    """Tự động dò tìm danh sách model Gemini khả dụng của API key."""
    discovered_ver = None
    candidates = []
    last_api_err = ""

    preferred = [
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-2.0-flash",
        "gemini-2.0-flash-lite",
        "gemini-1.5-flash",
        "gemini-1.5-flash-latest",
        "gemini-1.5-flash-8b",
        "gemini-2.5-pro",
        "gemini-1.5-pro",
        "gemini-pro",
    ]

    for ver in ["v1beta", "v1"]:
        try:
            m_url = f"https://generativelanguage.googleapis.com/{ver}/models?key={api_key}"
            m_res = requests.get(m_url, timeout=8)
            if m_res.status_code == 200:
                models = m_res.json().get("models", [])
                supported = [
                    m["name"].replace("models/", "")
                    for m in models
                    if "generateContent" in m.get("supportedGenerationMethods", [])
                ]
                ordered = [p for p in preferred if p in supported]
                for s in supported:
                    if s not in ordered and ("flash" in s or "pro" in s or "gemini" in s):
                        ordered.append(s)
                if ordered:
                    discovered_ver = ver
                    candidates = ordered
                    break
            else:
                try:
                    last_api_err = m_res.json().get("error", {}).get("message", m_res.text[:140])
                except Exception:
                    last_api_err = m_res.text[:140]
        except Exception as e:
            last_api_err = str(e)

    return discovered_ver, candidates, last_api_err


def _discover_openai_models(base_url: str, api_key: str) -> tuple:
    """Lấy danh sách model khả dụng từ API chuẩn OpenAI (/models)."""
    clean_base = (base_url or "").rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    try:
        res = requests.get(f"{clean_base}/models", headers=headers, timeout=8)
        if res.status_code == 200:
            data = res.json()
            items = data.get("data", []) if isinstance(data, dict) else []
            ids = [m.get("id") for m in items if isinstance(m, dict) and m.get("id")]
            return True, ids, ""
        else:
            try:
                err = res.json().get("error", {}).get("message", res.text[:140])
            except Exception:
                err = res.text[:140]
            return False, [], f"HTTP {res.status_code}: {err}"
    except Exception as e:
        return False, [], str(e)


def test_ai_api_key(provider: str = "gemini", api_key: str = "", base_url: str = None, model: str = None) -> dict:
    """Kiểm tra tính hợp lệ của API Key theo từng nhà cung cấp AI."""
    provider = (provider or "gemini").strip().lower()
    api_key = (api_key or "").strip()

    if provider != "custom" and not api_key:
        return {"success": False, "error": "Vui lòng nhập API Key!"}

    if provider == "gemini":
        ver, models, err = _discover_gemini_models(api_key)
        if models:
            return {
                "success": True,
                "provider": "gemini",
                "version": ver,
                "available_models": models[:8],
                "message": f"Kết nối Google Gemini thành công! Tìm thấy {len(models)} mô hình khả dụng.",
            }
        return {
            "success": False,
            "error": f"Google báo lỗi: {err}" if err else "Không thể kết nối đến máy chủ Google Gemini.",
        }

    preset = AI_PROVIDERS.get(provider, AI_PROVIDERS["custom"])
    target_base = (base_url or preset.get("base_url") or "").strip().rstrip("/")
    if not target_base:
        return {"success": False, "error": "Thiếu Base URL cho API tùy chỉnh."}

    ok, models, err = _discover_openai_models(target_base, api_key)
    if ok:
        # Ưu tiên xếp các model khuyên dùng lên đầu
        defaults = preset.get("default_models", [])
        prioritized = [m for m in defaults if m in models] + [m for m in models if m not in defaults]
        if not prioritized:
            prioritized = defaults
        return {
            "success": True,
            "provider": provider,
            "available_models": prioritized[:10],
            "message": f"Kết nối {preset['name']} thành công! Tìm thấy {len(models)} mô hình.",
        }

    # Một số endpoint tương thích không mở /models -> thử ping nhanh chat/completions
    test_model = (model or (preset.get("default_models") or ["gpt-4o-mini"])[0]).strip()
    try:
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        ping_res = requests.post(
            f"{target_base}/chat/completions",
            headers=headers,
            json={
                "model": test_model,
                "messages": [{"role": "user", "content": "Reply OK"}],
                "max_tokens": 5,
            },
            timeout=10,
        )
        if ping_res.status_code == 200:
            return {
                "success": True,
                "provider": provider,
                "available_models": [test_model],
                "message": f"Kết nối {preset['name']} thành công (Model: {test_model})!",
            }
        try:
            err = ping_res.json().get("error", {}).get("message", ping_res.text[:140])
        except Exception:
            err = ping_res.text[:140]
    except Exception as e:
        err = str(e)

    return {
        "success": False,
        "error": f"Lỗi kết nối {preset['name']}: {err}",
    }


def test_gemini_api_key(api_key: str) -> dict:
    """Hàm tương thích cũ để test riêng Gemini API Key."""
    return test_ai_api_key("gemini", api_key)


def _extract_json_array(raw_text: str) -> list:
    """Trích xuất mảng JSON an toàn từ phản hồi LLM (bỏ suy nghĩ <think> hoặc markdown ```json)."""
    txt = (raw_text or "").strip()
    # Loại bỏ khối <think>...</think> nếu dùng model reasoning (như Qwen3 / DeepSeek-R1)
    if "</think>" in txt:
        txt = txt.split("</think>")[-1].strip()
    if "```json" in txt:
        txt = txt.split("```json", 1)[1].split("```", 1)[0].strip()
    elif "```" in txt:
        txt = txt.split("```", 1)[1].split("```", 1)[0].strip()

    start_idx = txt.find("[")
    end_idx = txt.rfind("]")
    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
        txt = txt[start_idx:end_idx + 1]

    parsed = json.loads(txt)
    if not isinstance(parsed, list) or not parsed:
        raise ValueError("JSON rỗng hoặc không phải mảng")
    return parsed


def _build_translation_prompt(chunk_segments: list, prior_context: list = None, target_lang: str = "vi") -> str:
    """Tạo prompt dịch thuật chuẩn biên kịch, truyền kèm thời lượng giây để AI tự cân câu vừa miệng."""
    lang_label = "Tiếng Việt" if target_lang == "vi" else target_lang
    input_items = []
    for s in chunk_segments:
        dur = round(max(0.4, float(s.get("end", 0)) - float(s.get("start", 0))), 2)
        input_items.append({
            "id": s["id"],
            "sec": dur,
            "text": s["text"],
        })

    ctx_block = ""
    if prior_context:
        ctx_block = (
            "\nNgữ cảnh các câu thoại ngay trước đó (CHỈ ĐỂ THAM KHẢO giữ đúng xưng hô & mạch chuyện, KHÔNG dịch lại):\n"
            + json.dumps(prior_context, ensure_ascii=False)
            + "\n"
        )

    return f"""Bạn là biên kịch và chuyên gia dịch lồng tiếng video ngắn (TikTok, Douyin, Reels, Review) sang {lang_label}.
Nhiệm vụ: Dịch các câu thoại sau sang {lang_label} thật tự nhiên, sát ngữ cảnh đời sống/hài hước/kịch tính.

Quy tắc BẮT BUỘC:
1. Dịch thoát nghĩa, đúng văn nói người Việt, tuyệt đối tránh dịch máy từng chữ thô cứng.
2. Thống nhất đại từ xưng hô xuyên suốt các câu (tôi/tao/mày/bà/ông/anh/em...) dựa trên ngữ cảnh toàn đoạn.
3. Mỗi câu có trường "sec" (số giây nói thực tế trong video). Hãy viết câu dịch SÚC TÍCH, VỪA MIỆNG trong khoảng "sec" giây đó (khoảng 3-4 tiếng/giây) để người đọc lồng tiếng không bị nói quá gấp.
4. Nếu câu gốc có từ nghe nhầm do phát âm địa phương, hãy dựa vào ngữ cảnh xung quanh để hiểu đúng ý và dịch chuẩn nghĩa.
5. Trả về DUY NHẤT một mảng JSON hợp lệ đúng định dạng (không kèm lời chào, không giải thích):
[
  {{"id": 1, "translated": "câu dịch tự nhiên"}},
  ...
]
{ctx_block}
Danh sách câu cần dịch:
{json.dumps(input_items, ensure_ascii=False)}"""


def _call_gemini_chunk(prompt: str, api_key: str, ver: str, candidates: list) -> list:
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.25},
    }
    errors = []
    for model_name in candidates:
        url = f"https://generativelanguage.googleapis.com/{ver}/models/{model_name}:generateContent?key={api_key}"
        try:
            res = requests.post(url, json=payload, timeout=35)
        except Exception as e:
            errors.append(f"{model_name} ({e})")
            continue

        if res.status_code != 200:
            try:
                err_msg = res.json().get("error", {}).get("message", res.text[:120])
            except Exception:
                err_msg = res.text[:120]
            errors.append(f"{model_name} ({err_msg})")
            if res.status_code == 401 or "API key not valid" in err_msg or "API_KEY_INVALID" in err_msg:
                break
            continue

        try:
            text_resp = res.json()["candidates"][0]["content"]["parts"][0]["text"]
            parsed = _extract_json_array(text_resp)
            print(f"[Translator] Gemini dịch thành công với model: {model_name}")
            return parsed
        except Exception as e:
            errors.append(f"{model_name} (lỗi parse JSON: {e})")
            continue

    raise RuntimeError("; ".join(errors) if errors else "Không gọi được Gemini API")


def _call_openai_chunk(prompt: str, base_url: str, api_key: str, model_candidates: list) -> list:
    clean_base = (base_url or "").rstrip("/")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    errors = []
    for model_name in model_candidates:
        payload = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": "Bạn là chuyên gia dịch phụ đề & lồng tiếng video ngắn sang Tiếng Việt. Chỉ trả về mảng JSON hợp lệ."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.25,
        }
        try:
            res = requests.post(f"{clean_base}/chat/completions", headers=headers, json=payload, timeout=45)
        except Exception as e:
            errors.append(f"{model_name} ({e})")
            continue

        if res.status_code != 200:
            try:
                err_msg = res.json().get("error", {}).get("message", res.text[:140])
            except Exception:
                err_msg = res.text[:140]
            errors.append(f"{model_name} ({err_msg})")
            if res.status_code == 401:
                break
            continue

        try:
            text_resp = res.json()["choices"][0]["message"]["content"]
            parsed = _extract_json_array(text_resp)
            print(f"[Translator] {clean_base} dịch thành công với model: {model_name}")
            return parsed
        except Exception as e:
            errors.append(f"{model_name} (lỗi parse JSON: {e})")
            continue

    raise RuntimeError("; ".join(errors) if errors else "Không gọi được AI API")


def translate_with_ai_provider(
    segments: list,
    provider: str = "gemini",
    api_key: str = "",
    target_lang: str = "vi",
    base_url: str = None,
    model: str = None,
) -> list:
    """Dịch kịch bản bằng nhà cung cấp AI (Gemini, Groq, Cerebras, OpenRouter, DeepSeek, OpenAI, Custom)."""
    provider = (provider or "gemini").strip().lower()
    api_key = (api_key or "").strip()

    if provider != "custom" and not api_key:
        raise ValueError("Chưa nhập API Key")

    if provider == "gemini":
        ver, candidates, last_err = _discover_gemini_models(api_key)
        if not candidates:
            if last_err and ("API key not valid" in last_err or "API_KEY_INVALID" in last_err):
                raise ValueError("Mã Gemini API Key không hợp lệ. Vui lòng kiểm tra lại trên aistudio.google.com.")
            if last_err and ("PERMISSION_DENIED" in last_err or "quota" in last_err.lower()):
                raise ValueError(f"Lỗi quyền hoặc hạn mức Google: {last_err}")
            ver = "v1beta"
            candidates = AI_PROVIDERS["gemini"]["default_models"]
        if model and model.strip():
            m = model.strip()
            candidates = [m] + [c for c in candidates if c != m]
    else:
        preset = AI_PROVIDERS.get(provider, AI_PROVIDERS["custom"])
        target_base = (base_url or preset.get("base_url") or "").strip().rstrip("/")
        if not target_base:
            raise ValueError("Thiếu Base URL cho API")

        candidates = []
        if model and model.strip():
            candidates.append(model.strip())
        # Tự kiểm tra /models để chọn đúng model sống nếu dùng preset free
        ok, live_models, _ = _discover_openai_models(target_base, api_key)
        for m in preset.get("default_models", []):
            if (not ok or not live_models or m in live_models) and m not in candidates:
                candidates.append(m)
        if ok and live_models:
            for lm in live_models:
                if lm not in candidates and any(k in lm.lower() for k in ("qwen", "llama", "gpt", "deepseek", "gemma", "free")):
                    candidates.append(lm)
                    if len(candidates) >= 5:
                        break
        if not candidates:
            candidates = preset.get("default_models", ["gpt-4o-mini"])

    # Chia cụm giữ ngữ cảnh nếu video dài (> 55 câu) để tránh cắt cụt JSON & giữ mạch xưng hô
    chunk_size = 45 if len(segments) > 55 else len(segments)
    trans_map = {}
    prior_context = []

    for start_idx in range(0, len(segments), chunk_size):
        chunk = segments[start_idx:start_idx + chunk_size]
        prompt = _build_translation_prompt(chunk, prior_context=prior_context if start_idx > 0 else None, target_lang=target_lang)

        if provider == "gemini":
            parsed = _call_gemini_chunk(prompt, api_key, ver, candidates)
        else:
            parsed = _call_openai_chunk(prompt, target_base, api_key, candidates)

        chunk_ctx = []
        for item in parsed:
            if isinstance(item, dict) and "id" in item:
                val = str(item.get("translated", "")).strip()
                if val:
                    trans_map[item["id"]] = val
                    chunk_ctx.append({"id": item["id"], "translated": val})
        prior_context = chunk_ctx[-5:]

    # Ghép kết quả & tự bù câu nào bị sót qua Google Translate để đảm bảo 100% đủ phụ đề
    result = []
    for s in segments:
        tr = trans_map.get(s["id"], "").strip()
        if not tr:
            tr = translate_single_google(s["text"], target_lang=target_lang, source_lang="auto") or s["text"]
        result.append({
            "id": s["id"],
            "start": s["start"],
            "end": s["end"],
            "original_text": s["text"],
            "translated_text": tr,
        })
    return result


def translate_with_gemini(segments: list, api_key: str, target_lang: str = "vi") -> list:
    """Hàm tương thích cũ gọi Gemini."""
    return translate_with_ai_provider(segments, provider="gemini", api_key=api_key, target_lang=target_lang)


def translate_segments_with_meta(
    segments: list,
    target_lang: str = "vi",
    source_lang: str = "auto",
    gemini_api_key: str = None,
    ai_provider: str = "gemini",
    ai_base_url: str = None,
    ai_model: str = None,
) -> dict:
    """
    Dịch toàn bộ danh sách segments sang Tiếng Việt kèm metadata (engine, warning).
    Hỗ trợ Google Translate (0đ không cần key) hoặc AI API (Gemini, Groq, Cerebras, OpenRouter, DeepSeek, OpenAI).
    """
    if not segments:
        return {"segments": [], "engine": "none", "warning": None}

    provider = (ai_provider or "gemini").strip().lower()
    api_key = (gemini_api_key or "").strip()
    warning = None

    if provider != "google" and (api_key or provider == "custom"):
        preset_name = AI_PROVIDERS.get(provider, {}).get("name", provider.upper())
        try:
            print(f"[Translator] Đang dịch kịch bản bằng {preset_name}...")
            trans_ai = translate_with_ai_provider(
                segments,
                provider=provider,
                api_key=api_key,
                target_lang=target_lang,
                base_url=ai_base_url,
                model=ai_model,
            )
            return {"segments": trans_ai, "engine": preset_name, "warning": None}
        except Exception as e:
            print(f"[Cảnh báo] {preset_name} fallback sang Google Translate: {e}")
            warning = f"{preset_name} không phản hồi ({str(e)}). Hệ thống đã tự động chuyển sang Google Translate để tiếp tục."

    original_texts = [s.get("text", "").strip() for s in segments]
    translated_texts = translate_batch_google(original_texts, target_lang=target_lang, source_lang=source_lang)

    translated_segments = []
    for idx, seg in enumerate(segments):
        orig = original_texts[idx]
        trans = translated_texts[idx] if idx < len(translated_texts) and translated_texts[idx].strip() else ""
        if not trans:
            trans = translate_single_google(orig, target_lang, source_lang) or orig

        translated_segments.append({
            "id": seg["id"],
            "start": seg["start"],
            "end": seg["end"],
            "original_text": orig,
            "translated_text": trans,
        })

    return {"segments": translated_segments, "engine": "Google Translate", "warning": warning}


def translate_segments(segments: list, target_lang: str = "vi", source_lang: str = "auto", gemini_api_key: str = None) -> list:
    """Hàm tương thích cũ, trả về trực tiếp danh sách segments."""
    res = translate_segments_with_meta(segments, target_lang=target_lang, source_lang=source_lang, gemini_api_key=gemini_api_key)
    return res["segments"]
