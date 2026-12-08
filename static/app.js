let currentTaskId = null;
let currentSegments = [];
let selectedFile = null;
let isLicenseActivated = false;
let currentHwid = "";
let systemInfoCache = null;

const PROVIDER_HINTS = {
  gemini: "Google Gemini API Key (Tạo miễn phí tại aistudio.google.com):",
  groq: "Groq API Key (Tạo miễn phí không cần thẻ tại console.groq.com):",
  cerebras: "Cerebras API Key (Miễn phí 1M token/ngày tại cloud.cerebras.ai):",
  openrouter: "OpenRouter API Key (Nhiều model :free tại openrouter.ai/keys):",
  deepseek: "DeepSeek API Key (Trả phí siêu rẻ, dịch Trung-Việt rất chuẩn):",
  openai: "OpenAI API Key (platform.openai.com - Pay-as-you-go):",
  custom: "API Key (Bỏ trống nếu chạy Ollama Local không cần key):"
};

function getSavedAiConfig() {
  try {
    const keysMap = JSON.parse(localStorage.getItem("vidsub_ai_keys") || "{}");
    const legacyGemini = localStorage.getItem("vidsub_gemini_key");
    if (legacyGemini && !keysMap.gemini) keysMap.gemini = legacyGemini;
    const modelsMap = JSON.parse(localStorage.getItem("vidsub_ai_models") || "{}");
    const provider = localStorage.getItem("vidsub_ai_provider") || "gemini";
    const baseUrl = localStorage.getItem("vidsub_ai_base_url") || "";
    return { provider, keysMap, modelsMap, baseUrl };
  } catch (e) {
    return { provider: "gemini", keysMap: {}, modelsMap: {}, baseUrl: "" };
  }
}

function saveCurrentAiConfig() {
  try {
    const provider = (document.getElementById("aiProviderSelect")?.value || "gemini").trim();
    const key = (document.getElementById("geminiKeyInput")?.value || "").trim();
    const model = (document.getElementById("aiModelInput")?.value || "").trim();
    const baseUrl = (document.getElementById("aiBaseUrlInput")?.value || "").trim();

    const cfg = getSavedAiConfig();
    if (key) cfg.keysMap[provider] = key;
    else delete cfg.keysMap[provider];

    if (model) cfg.modelsMap[provider] = model;
    else delete cfg.modelsMap[provider];

    localStorage.setItem("vidsub_ai_provider", provider);
    localStorage.setItem("vidsub_ai_keys", JSON.stringify(cfg.keysMap));
    localStorage.setItem("vidsub_ai_models", JSON.stringify(cfg.modelsMap));
    if (baseUrl) localStorage.setItem("vidsub_ai_base_url", baseUrl);
    if (provider === "gemini" && key) localStorage.setItem("vidsub_gemini_key", key);
  } catch (e) {}
}

function populateModelSuggestions(provider, customModels = null) {
  const dl = document.getElementById("aiModelSuggestions");
  if (!dl) return;
  dl.innerHTML = "";
  let models = customModels;
  if (!models && systemInfoCache?.ai_providers?.[provider]) {
    models = systemInfoCache.ai_providers[provider].default_models || [];
  }
  (models || []).forEach(m => {
    const opt = document.createElement("option");
    opt.value = m;
    dl.appendChild(opt);
  });
}

function onAiProviderChange() {
  const providerEl = document.getElementById("aiProviderSelect");
  if (!providerEl) return;
  const provider = providerEl.value;
  const baseRow = document.getElementById("aiBaseUrlRow");
  const keyLabel = document.getElementById("aiKeyLabel");
  const keyInput = document.getElementById("geminiKeyInput");
  const modelInput = document.getElementById("aiModelInput");
  const baseInput = document.getElementById("aiBaseUrlInput");
  const statusEl = document.getElementById("geminiTestStatus");

  if (baseRow) {
    if (provider === "custom") baseRow.classList.remove("hidden");
    else baseRow.classList.add("hidden");
  }
  if (keyLabel) keyLabel.innerText = PROVIDER_HINTS[provider] || "API Key:";
  if (statusEl) statusEl.innerText = "";

  const cfg = getSavedAiConfig();
  if (keyInput) keyInput.value = cfg.keysMap[provider] || "";
  if (modelInput) modelInput.value = cfg.modelsMap[provider] || "";
  if (baseInput && !baseInput.value && cfg.baseUrl) baseInput.value = cfg.baseUrl;

  localStorage.setItem("vidsub_ai_provider", provider);
  populateModelSuggestions(provider);
}

async function loadSystemInfo() {
  try {
    const res = await fetch("/api/system/info");
    if (!res.ok) return;
    const data = await res.json();
    systemInfoCache = data;
    const hwBadge = document.getElementById("hardwareBadgeText");
    if (hwBadge && data.device_label) {
      hwBadge.innerText = data.device_label;
    }
    const provider = document.getElementById("aiProviderSelect")?.value || "gemini";
    populateModelSuggestions(provider);
    updateLocalTtsUi(data.local_tts);
  } catch (e) {
    console.log("System info check:", e);
  }
}

function updateLocalTtsUi(localTts) {
  if (!localTts) return;
  const badge = document.getElementById("localTtsStatusBadge");
  const dlBtn = document.getElementById("downloadLocalTtsBtn");
  const refSel = document.getElementById("refClipSelect");

  if (badge) {
    if (localTts.installed) {
      badge.className = "text-[11px] text-emerald-400 font-medium";
      badge.innerHTML = localTts.clone_ready
        ? '<i class="fa-solid fa-circle-check"></i> Đã sẵn sàng Giọng Local & Clone (Offline 100%)'
        : '<i class="fa-solid fa-circle-check"></i> Đã có Giọng Local (Sẵn sàng Offline)';
    } else {
      badge.className = "text-[11px] text-yellow-400 font-medium";
      badge.innerHTML = '<i class="fa-solid fa-triangle-exclamation"></i> Chưa có Gói Giọng Local (File 2)';
    }
  }
  if (dlBtn) {
    if (localTts.installed && localTts.clone_ready) dlBtn.classList.add("hidden");
    else dlBtn.classList.remove("hidden");
  }
  if (refSel) {
    const currentVal = refSel.value;
    const clips = localTts.custom_clips || [];
    refSel.innerHTML = clips.length
      ? clips.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("")
      : '<option value="">-- Chưa có tệp giọng mẫu --</option>';
    if (currentVal && clips.includes(currentVal)) {
      refSel.value = currentVal;
    }
  }
}

function onVoiceChange() {
  const voice = document.getElementById("voiceSelect")?.value || "female";
  const panel = document.getElementById("localTtsPanel");
  const cloneBox = document.getElementById("voiceCloneBox");

  if (voice.startsWith("local:")) {
    if (panel) panel.classList.remove("hidden");
    if (voice === "local:clone") {
      if (cloneBox) cloneBox.classList.remove("hidden");
    } else if (cloneBox) {
      cloneBox.classList.add("hidden");
    }
    if (!systemInfoCache) loadSystemInfo();
    else updateLocalTtsUi(systemInfoCache.local_tts);
  } else {
    if (panel) panel.classList.add("hidden");
    if (cloneBox) cloneBox.classList.add("hidden");
  }
}

async function downloadLocalVoicePack() {
  const btn = document.getElementById("downloadLocalTtsBtn");
  const badge = document.getElementById("localTtsStatusBadge");
  if (!btn) return;
  const orig = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Đang tải (~360MB)...';
  if (badge) {
    badge.className = "text-[11px] text-brand font-medium";
    badge.innerText = "Đang tải Gói Giọng Local về máy, vui lòng giữ nguyên tab...";
  }
  try {
    const res = await fetch("/api/tts/local/download", { method: "POST" });
    const data = await res.json();
    if (!res.ok || !data.success) {
      alert("Lỗi tải gói giọng Local: " + (data.error || "Không xác định"));
    } else {
      if (systemInfoCache) systemInfoCache.local_tts = data.local_tts;
      updateLocalTtsUi(data.local_tts);
      alert("🎉 Tải Gói Giọng Local thành công! Từ nay bạn có thể dùng offline 100% không cần mạng.");
    }
  } catch (e) {
    alert("Lỗi kết nối khi tải gói giọng: " + e.message);
  } finally {
    btn.disabled = false;
    btn.innerHTML = orig;
  }
}

async function uploadRefVoiceFile(input) {
  if (!input.files || !input.files[0]) return;
  const file = input.files[0];
  const btn = document.getElementById("uploadRefBtn");
  const orig = btn ? btn.innerHTML : "";
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Đang nạp...';
  }
  try {
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch("/api/tts/local/upload-ref", { method: "POST", body: fd });
    const data = await res.json();
    if (!res.ok || !data.success) {
      alert("Lỗi nạp tệp giọng mẫu: " + (data.error || "Không xác định"));
      return;
    }
    if (systemInfoCache) systemInfoCache.local_tts = data.local_tts;
    updateLocalTtsUi(data.local_tts);
    const refSel = document.getElementById("refClipSelect");
    if (refSel && data.clip_name) refSel.value = data.clip_name;
  } catch (e) {
    alert("Lỗi kết nối: " + e.message);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = orig;
    }
    input.value = "";
  }
}

function switchTab(mode) {
  const tabLinkBtn = document.getElementById("tabLinkBtn");
  const tabFileBtn = document.getElementById("tabFileBtn");
  const tabLinkArea = document.getElementById("tabLinkArea");
  const tabFileArea = document.getElementById("tabFileArea");

  if (mode === "link") {
    tabLinkBtn.className = "font-medium text-sm flex items-center gap-2 text-brand border-b-2 border-brand pb-2";
    tabFileBtn.className = "font-medium text-sm flex items-center gap-2 text-gray-400 hover:text-white pb-2";
    tabLinkArea.classList.remove("hidden");
    tabFileArea.classList.add("hidden");
  } else {
    tabFileBtn.className = "font-medium text-sm flex items-center gap-2 text-brand border-b-2 border-brand pb-2";
    tabLinkBtn.className = "font-medium text-sm flex items-center gap-2 text-gray-400 hover:text-white pb-2";
    tabFileArea.classList.remove("hidden");
    tabLinkArea.classList.add("hidden");
  }
}

function handleFileSelected(input) {
  if (input.files && input.files[0]) {
    selectedFile = input.files[0];
    document.getElementById("fileNameLabel").innerText = `Đã chọn: ${selectedFile.name} (${(selectedFile.size / (1024*1024)).toFixed(1)} MB)`;
    document.getElementById("uploadBtn").classList.remove("hidden");
  }
}

function toggleGeminiModal() {
  const area = document.getElementById("geminiKeyArea");
  area.classList.toggle("hidden");
}

async function testGeminiKey() {
  const provider = (document.getElementById("aiProviderSelect")?.value || "gemini").trim();
  const input = document.getElementById("geminiKeyInput");
  const key = input ? input.value.trim() : "";
  const model = (document.getElementById("aiModelInput")?.value || "").trim();
  const baseUrl = (document.getElementById("aiBaseUrlInput")?.value || "").trim();
  const statusEl = document.getElementById("geminiTestStatus");
  const btn = document.getElementById("geminiTestBtn");

  if (provider !== "custom" && !key) {
    alert("Vui lòng dán mã API Key vào ô trước khi bấm kiểm tra!");
    return;
  }

  const origHtml = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> <span>Đang kiểm tra...</span>';
  if (statusEl) statusEl.innerText = "";

  try {
    const res = await fetch("/api/ai/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        provider: provider,
        key: key,
        base_url: baseUrl || null,
        model: model || null
      })
    });
    const data = await res.json();
    if (data.success) {
      saveCurrentAiConfig();
      if (data.available_models?.length) {
        populateModelSuggestions(provider, data.available_models);
      }
      alert("🎉 KẾT NỐI AI THÀNH CÔNG!\n\n" + data.message + "\nCác mô hình hỗ trợ: " + (data.available_models || []).join(", "));
      if (statusEl) {
        statusEl.className = "text-[11px] text-emerald-400 font-medium";
        statusEl.innerHTML = '<i class="fa-solid fa-circle-check"></i> Đã kết nối AI';
      }
    } else {
      alert("❌ LỖI XÁC THỰC API:\n\n" + data.error);
      if (statusEl) {
        statusEl.className = "text-[11px] text-red-400 font-medium";
        statusEl.innerHTML = '<i class="fa-solid fa-circle-xmark"></i> Key không hợp lệ';
      }
    }
  } catch (err) {
    alert("Lỗi kết nối máy chủ: " + err.message);
  } finally {
    btn.disabled = false;
    btn.innerHTML = origHtml;
  }
}

function updateProgress(text, percent) {
  const card = document.getElementById("progressCard");
  const pText = document.getElementById("progressText");
  const pBar = document.getElementById("progressBar");
  const pPercent = document.getElementById("progressPercent");

  card.classList.remove("hidden");
  pText.innerHTML = `<i class="fa-solid fa-spinner fa-spin text-brand"></i> ${text}`;
  pBar.style.width = `${percent}%`;
  pPercent.innerText = `${percent}%`;
}

function hideProgress() {
  document.getElementById("progressCard").classList.add("hidden");
}

async function startResolveVideo() {
  if (!isLicenseActivated) {
    openLicenseModal();
    return;
  }
  const url = document.getElementById("videoUrlInput").value.trim();
  if (!url) {
    alert("Vui lòng dán link video (YouTube, Douyin hoặc TikTok)!");
    return;
  }

  const modelSize = document.querySelector('input[name="modelSize"]:checked').value;
  const geminiKey = document.getElementById("geminiKeyInput").value.trim();
  const aiProvider = document.getElementById("aiProviderSelect")?.value || "gemini";
  const aiModel = document.getElementById("aiModelInput")?.value.trim() || "";
  const aiBaseUrl = document.getElementById("aiBaseUrlInput")?.value.trim() || "";
  saveCurrentAiConfig();

  document.getElementById("resolveBtn").disabled = true;
  document.getElementById("resultSection").classList.add("hidden");
  document.getElementById("editorSection").classList.add("hidden");

  updateProgress("Đang tải video từ link (YouTube / Douyin)...", 25);

  try {
    const res = await fetch("/api/resolve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url: url,
        model_size: modelSize,
        gemini_key: geminiKey || null,
        ai_provider: aiProvider,
        ai_model: aiModel || null,
        ai_base_url: aiBaseUrl || null
      })
    });

    const data = await res.json();
    if (!data.success) {
      alert("Lỗi: " + (data.error || "Không thể tải và bóc băng video"));
      hideProgress();
      document.getElementById("resolveBtn").disabled = false;
      return;
    }

    updateProgress("Hoàn tất bóc băng & dịch phụ đề!", 100);
    setTimeout(() => {
      hideProgress();
      document.getElementById("resolveBtn").disabled = false;
      displayEditor(data);
    }, 600);

  } catch (err) {
    alert("Lỗi kết nối máy chủ: " + err.message);
    hideProgress();
    document.getElementById("resolveBtn").disabled = false;
  }
}

async function startUploadVideo() {
  if (!isLicenseActivated) {
    openLicenseModal();
    return;
  }
  if (!selectedFile) {
    alert("Vui lòng chọn tệp video!");
    return;
  }

  const modelSize = document.querySelector('input[name="modelSize"]:checked').value;
  const geminiKey = document.getElementById("geminiKeyInput").value.trim();
  const aiProvider = document.getElementById("aiProviderSelect")?.value || "gemini";
  const aiModel = document.getElementById("aiModelInput")?.value.trim() || "";
  const aiBaseUrl = document.getElementById("aiBaseUrlInput")?.value.trim() || "";
  saveCurrentAiConfig();

  document.getElementById("uploadBtn").disabled = true;
  document.getElementById("resultSection").classList.add("hidden");
  document.getElementById("editorSection").classList.add("hidden");

  updateProgress("Đang tải tệp video lên và bóc băng âm thanh...", 40);

  const formData = new FormData();
  formData.append("file", selectedFile);
  formData.append("model_size", modelSize);
  formData.append("ai_provider", aiProvider);
  if (geminiKey) formData.append("gemini_key", geminiKey);
  if (aiModel) formData.append("ai_model", aiModel);
  if (aiBaseUrl) formData.append("ai_base_url", aiBaseUrl);

  try {
    const res = await fetch("/api/upload", {
      method: "POST",
      body: formData
    });

    const data = await res.json();
    if (!data.success) {
      alert("Lỗi: " + (data.error || "Không thể xử lý tệp"));
      hideProgress();
      document.getElementById("uploadBtn").disabled = false;
      return;
    }

    updateProgress("Hoàn tất xử lý video!", 100);
    setTimeout(() => {
      hideProgress();
      document.getElementById("uploadBtn").disabled = false;
      displayEditor(data);
    }, 600);

  } catch (err) {
    alert("Lỗi kết nối: " + err.message);
    hideProgress();
    document.getElementById("uploadBtn").disabled = false;
  }
}

function displayEditor(data) {
  currentTaskId = data.task_id;
  currentSegments = data.segments || [];

  document.getElementById("videoTitleDisplay").innerText = data.title || `Video ${currentTaskId}`;
  const engineText = data.translation_engine || "Google Translate";
  document.getElementById("detectedLangBadge").innerText = `Ngôn ngữ: ${data.detected_language.toUpperCase()} · Dịch: ${engineText}`;
  document.getElementById("segmentCountBadge").innerText = `${currentSegments.length} câu`;

  if (data.gemini_warning) {
    alert("⚠️ Thông báo Gemini API:\n" + data.gemini_warning);
  }

  // Set video source
  const player = document.getElementById("previewPlayer");
  player.src = data.preview_url;

  // Cập nhật text xem trước phụ đề mẫu
  const liveBadge = document.getElementById("subLivePreviewBadge");
  if (liveBadge && currentSegments.length > 0 && currentSegments[0].translated_text) {
    liveBadge.innerText = currentSegments[0].translated_text;
  }

  // Render subtitle segments
  const container = document.getElementById("segmentsListContainer");
  container.innerHTML = "";

  currentSegments.forEach((seg, idx) => {
    const item = document.createElement("div");
    item.className = "p-3 rounded-lg bg-black/40 border border-brand-border/60 hover:border-brand/50 transition space-y-1.5";
    item.innerHTML = `
      <div class="flex items-center justify-between text-[11px] text-gray-400">
        <button onclick="seekVideo(${seg.start})" class="text-brand hover:underline font-mono flex items-center gap-1">
          <i class="fa-regular fa-clock"></i> ${formatTime(seg.start)} - ${formatTime(seg.end)}
        </button>
        <span class="text-gray-500">#${seg.id}</span>
      </div>
      ${seg.original_text ? `<p class="text-xs text-gray-400 italic line-clamp-1">${escapeHtml(seg.original_text)}</p>` : ''}
      <textarea id="seg_text_${idx}" onchange="updateSegmentText(${idx}, this.value)" rows="2" class="w-full px-2.5 py-1.5 text-xs rounded bg-black/60 border border-brand-border text-white focus:border-brand outline-none transition custom-scrollbar">${escapeHtml(seg.translated_text || '')}</textarea>
    `;
    container.appendChild(item);
  });

  document.getElementById("editorSection").classList.remove("hidden");
  document.getElementById("editorSection").scrollIntoView({ behavior: "smooth" });
}

function seekVideo(seconds) {
  const player = document.getElementById("previewPlayer");
  if (player) {
    player.currentTime = seconds;
    player.play();
  }
}

function updateSegmentText(idx, newText) {
  if (currentSegments[idx]) {
    currentSegments[idx].translated_text = newText;
  }
}

async function submitRenderTask() {
  if (!currentTaskId || !currentSegments.length) {
    alert("Không tìm thấy dữ liệu phụ đề để render!");
    return;
  }

  // Update latest text from textareas
  currentSegments.forEach((seg, idx) => {
    const el = document.getElementById(`seg_text_${idx}`);
    if (el) seg.translated_text = el.value.trim();
  });

  const voice = document.getElementById("voiceSelect").value;
  const speed = parseFloat(document.getElementById("speedSelect").value);
  const ducking = parseFloat(document.getElementById("duckingSelect").value);
  const enableDubbing = document.getElementById("enableDubbingCheck").checked;
  const burnSub = document.getElementById("burnSubCheck").checked;
  const marginV = parseInt(document.getElementById("marginVRange").value) || 25;
  const coverBg = document.getElementById("coverBgCheck").checked;
  const refClip = document.getElementById("refClipSelect")?.value || "";

  if (enableDubbing && voice === "local:clone" && !refClip) {
    alert("Vui lòng nhấn 'Nạp giọng mẫu' để tải lên đoạn giọng 5-15 giây trước khi xuất video bằng chế độ Clone Giọng!");
    return;
  }

  document.getElementById("startRenderBtn").disabled = true;
  document.getElementById("resultSection").classList.add("hidden");

  const renderMsg = voice.startsWith("local:")
    ? "Đang tổng hợp giọng đọc Local CPU (nhất quán 100%) & ghép video... Lần đầu có thể mất 30-90 giây."
    : "Đang tạo giọng đọc AI & kết xuất video (khoảng 20-60 giây, vui lòng không tắt tab)...";
  updateProgress(renderMsg, 50);

  try {
    const res = await fetch("/api/render", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        task_id: currentTaskId,
        segments: currentSegments,
        voice: voice,
        speed: speed,
        enable_dubbing: enableDubbing,
        burn_sub: burnSub,
        bgm_volume: ducking,
        margin_v: marginV,
        cover_bg: coverBg,
        ref_clip: (voice === "local:clone" ? refClip : null)
      })
    });

    const data = await res.json();
    if (!res.ok || !data.success) {
      const errMsg = data.error || data.detail || (typeof data === 'string' ? data : "Không xác định");
      alert("Lỗi xuất video: " + errMsg);
      hideProgress();
      document.getElementById("startRenderBtn").disabled = false;
      return;
    }

    updateProgress("Xuất video thành công!", 100);
    setTimeout(() => {
      hideProgress();
      document.getElementById("startRenderBtn").disabled = false;
      showFinalResult(data);
    }, 600);

  } catch (err) {
    alert("Lỗi kết nối render: " + err.message);
    hideProgress();
    document.getElementById("startRenderBtn").disabled = false;
  }
}

function showFinalResult(data) {
  const resultSec = document.getElementById("resultSection");
  const finalPlayer = document.getElementById("finalVideoPlayer");
  const dlVideoBtn = document.getElementById("downloadVideoBtn");
  const dlSrtBtn = document.getElementById("downloadSrtBtn");

  finalPlayer.src = data.video_url;
  dlVideoBtn.href = data.video_url;
  dlSrtBtn.href = data.srt_url;

  resultSec.classList.remove("hidden");
  resultSec.scrollIntoView({ behavior: "smooth" });
}

async function resetApp() {
  const previousTaskId = currentTaskId;
  currentTaskId = null;
  currentSegments = [];
  selectedFile = null;

  // Giải phóng thẻ video trong trình duyệt để Windows mở khóa tệp
  const previewPlayer = document.getElementById("previewPlayer");
  if (previewPlayer) {
    previewPlayer.pause();
    previewPlayer.removeAttribute("src");
    previewPlayer.load();
  }
  const finalPlayer = document.getElementById("finalVideoPlayer");
  if (finalPlayer) {
    finalPlayer.pause();
    finalPlayer.removeAttribute("src");
    finalPlayer.load();
  }

  document.getElementById("videoUrlInput").value = "";
  document.getElementById("fileInput").value = "";
  document.getElementById("fileNameLabel").innerText = "Nhấn hoặc kéo thả video vào đây";
  document.getElementById("uploadBtn").classList.add("hidden");
  document.getElementById("editorSection").classList.add("hidden");
  document.getElementById("resultSection").classList.add("hidden");
  window.scrollTo({ top: 0, behavior: "smooth" });

  // Gửi yêu cầu giải phóng bộ nhớ cho tác vụ vừa hoàn tất
  if (previousTaskId) {
    setTimeout(async () => {
      try {
        await fetch("/api/cleanup", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ task_id: previousTaskId })
        });
      } catch (err) {
        console.log("Cleanup log:", err);
      }
    }, 600);
  }
}

function formatTime(seconds) {
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
}

function escapeHtml(text) {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

// === ĐIỀU CHỈNH VỊ TRÍ & HỘP NỀN PHỤ ĐỀ (SUBTITLE POSITIONING & BOX) ===
function onMarginVSliderChange(val) {
  const disp = document.getElementById("marginVDisplay");
  if (disp) disp.innerText = val + " px";
  const container = document.getElementById("subLivePreviewContainer");
  if (container) {
    // Tỷ lệ mô phỏng tương ứng trên khung preview video
    container.style.bottom = Math.round(val * 1.1 + 8) + "px";
  }
}

function setMarginVPreset(val) {
  const slider = document.getElementById("marginVRange");
  if (slider) {
    slider.value = val;
    onMarginVSliderChange(val);
  }
}

function onCoverBgChange(checked) {
  const badge = document.getElementById("subLivePreviewBadge");
  if (badge) {
    if (checked) {
      badge.className = "px-3 py-1 text-xs text-white bg-black/95 rounded border border-white/20 select-none shadow-xl font-medium tracking-wide";
    } else {
      badge.className = "px-3 py-1 text-xs text-white bg-transparent border-0 select-none shadow-none font-bold drop-shadow-[0_2px_4px_rgba(0,0,0,1)] tracking-wide";
    }
  }
}

// === QUẢN LÝ BẢN QUYỀN CLOUD (GOOGLE SHEETS) ===
let licenseDetails = null;

async function checkLicenseStatus() {
  try {
    const res = await fetch("/api/license/status");
    const data = await res.json();
    applyLicenseState(data);
  } catch (err) {
    console.error("Lỗi kiểm tra bản quyền:", err);
  }
}

async function refreshLicenseStatus() {
  const btn = document.getElementById("checkCloudLicenseBtn");
  const origHtml = btn ? btn.innerHTML : "";
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> <span>Đang kết nối Google Sheets...</span>';
  }

  try {
    const res = await fetch("/api/license/refresh", { method: "POST" });
    const data = await res.json();
    applyLicenseState(data);

    if (data.activated) {
      alert(`🎉 CHÚC MỪNG!\nBản quyền của bạn đã được kích hoạt thành công!\n- Gói: ${data.plan || 'Bản quyền'}\n- Hạn dùng đến: ${data.expires || 'Hợp lệ'}`);
    } else {
      const msg = data.message || "Mã máy của bạn chưa được kích hoạt trên hệ thống.";
      alert(`⚠️ Thông báo:\n${msg}\n\nVui lòng nhắn tin Zalo/Telegram cho Admin kèm Mã máy (HWID) để được kích hoạt.`);
    }
  } catch (err) {
    alert("Không thể kết nối đến máy chủ: " + err.message);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = origHtml;
    }
  }
}

function applyLicenseState(data) {
  licenseDetails = data;
  isLicenseActivated = !!data.activated;
  currentHwid = data.hwid || currentHwid;

  const hwidEl = document.getElementById("modalHwidDisplay");
  if (hwidEl && currentHwid) hwidEl.innerText = currentHwid;

  const badge = document.getElementById("licenseBadge");
  const modal = document.getElementById("licenseModal");
  const statusBox = document.getElementById("modalStatusBox");
  const closeBtn = document.getElementById("modalCloseBtn");

  if (data.activated) {
    const days = data.days_left !== undefined ? data.days_left : 365;
    const planText = data.plan || "Bản quyền";
    badge.className = "inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 font-medium cursor-pointer shadow-sm";
    badge.innerHTML = `<i class="fa-solid fa-circle-check text-emerald-400"></i> <span>${planText} (Còn ${days} ngày)</span>`;
    if (modal) modal.classList.add("hidden");
    if (closeBtn) closeBtn.classList.remove("hidden");
  } else {
    let statusText = "Chưa Kích Hoạt";
    let alertMsg = data.message || "Mã máy chưa được đăng ký trong hệ thống. Vui lòng gửi mã máy này cho Admin để kích hoạt!";
    
    if (data.status === "EXPIRED") {
      statusText = "Đã Hết Hạn";
      alertMsg = `Bản quyền của bạn đã hết hạn vào ngày ${data.expires || ''}. Vui lòng liên hệ Admin để gia hạn tiếp (Gói 6 Tháng hoặc 1 Năm)!`;
    } else if (data.status === "BLOCKED") {
      statusText = "Bị Tạm Khóa";
      alertMsg = "Bản quyền này đã bị tạm khóa bởi Quản trị viên. Vui lòng liên hệ Admin để được hỗ trợ!";
    }

    badge.className = "inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-yellow-500/10 border border-yellow-500/30 text-yellow-400 font-medium cursor-pointer";
    badge.innerHTML = `<i class="fa-solid fa-lock text-yellow-400"></i> <span>${statusText}</span>`;
    
    if (statusBox) {
      statusBox.innerHTML = `<i class="fa-solid fa-circle-info mt-0.5"></i> <span>${alertMsg}</span>`;
      if (data.status === "BLOCKED" || data.status === "EXPIRED") {
        statusBox.className = "p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-red-300 text-xs flex items-start gap-2 leading-relaxed";
      } else {
        statusBox.className = "p-3 rounded-xl bg-yellow-500/10 border border-yellow-500/30 text-yellow-300 text-xs flex items-start gap-2 leading-relaxed";
      }
    }
    if (closeBtn) closeBtn.classList.add("hidden");
    if (modal) modal.classList.remove("hidden");
  }
}

function openLicenseModal() {
  const modal = document.getElementById("licenseModal");
  if (modal) {
    modal.classList.remove("hidden");
    const hwidEl = document.getElementById("modalHwidDisplay");
    if (hwidEl && currentHwid) {
      hwidEl.innerText = currentHwid;
    }
    const closeBtn = document.getElementById("modalCloseBtn");
    if (closeBtn) {
      if (isLicenseActivated) closeBtn.classList.remove("hidden");
      else closeBtn.classList.add("hidden");
    }
  }
}

function closeLicenseModal() {
  if (isLicenseActivated) {
    const modal = document.getElementById("licenseModal");
    if (modal) modal.classList.add("hidden");
  }
}

function copyHwid() {
  if (!currentHwid) return;
  navigator.clipboard.writeText(currentHwid).then(() => {
    const btnText = document.getElementById("copyBtnText");
    if (btnText) {
      btnText.innerText = "Đã sao chép!";
      setTimeout(() => { btnText.innerText = "Sao chép mã máy"; }, 2000);
    }
  }).catch(() => {
    prompt("Sao chép mã máy tính của bạn:", currentHwid);
  });
}

async function submitMasterKey() {
  const keyInput = document.getElementById("masterKeyInput");
  const key = keyInput ? keyInput.value.trim() : "";
  if (!key) {
    alert("Vui lòng nhập Master Key!");
    return;
  }

  try {
    const res = await fetch("/api/license/activate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ key: key })
    });
    const data = await res.json();
    if (data.success) {
      alert("🎉 " + data.message);
      await checkLicenseStatus();
    } else {
      alert("❌ " + (data.error || "Master Key không chính xác!"));
    }
  } catch (err) {
    alert("Lỗi kết nối: " + err.message);
  }
}

function initSavedGeminiKey() {
  try {
    const cfg = getSavedAiConfig();
    const provEl = document.getElementById("aiProviderSelect");
    if (provEl && cfg.provider) provEl.value = cfg.provider;
    onAiProviderChange();

    const activeKey = cfg.keysMap[cfg.provider] || "";
    if (activeKey) {
      const gArea = document.getElementById("geminiKeyArea");
      if (gArea) gArea.classList.remove("hidden");
    }
  } catch (e) {}
}

// Khởi chạy kiểm tra bản quyền & thông tin phần cứng ngay khi nạp xong script
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", () => {
    checkLicenseStatus();
    initSavedGeminiKey();
    loadSystemInfo();
  });
} else {
  checkLicenseStatus();
  initSavedGeminiKey();
  loadSystemInfo();
}
