/**
 * Pestaña 1: Estudio IA + CorelDRAW Directo (Orquestador Antigravity)
 * Conecta Letreros Pro con /api/corel-studio/* para desglosar imágenes y diseñar
 * en capas nativas editables directamente dentro de CorelDRAW (2022 v24 / 2026 v27).
 */

(function () {
  const state = {
    requests: [],
    pendingFiles: [], // Array<{ file: File, previewUrl: string }>
    sending: false,
    pollTimer: null,
    lastSig: "",
    activeIdsSeenRunning: new Set(),
    modalDismissedManually: false,
    lastBridgeInfo: null,
  };

  const DEST_LABELS = {
    coreldraw_new: "CorelDRAW (Doc nuevo)",
    coreldraw_active: "CorelDRAW (Doc activo)",
    layers_png: "Capas PNG + JSON",
  };

  const COREL_LABELS = {
    "24": "CorelDRAW 2022",
    "27": "CorelDRAW v27",
    auto: "CorelDRAW Auto",
  };

  function el(id) {
    return document.getElementById(id);
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function isTabVisible() {
    const tab = el("tab-corel-ia");
    return Boolean(tab && !tab.classList.contains("hidden"));
  }

  function setPill(pillEl, ok, text) {
    if (!pillEl) return;
    pillEl.className =
      "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-extrabold border " +
      (ok
        ? "bg-emerald-50 text-emerald-900 border-emerald-300"
        : "bg-amber-50 text-amber-900 border-amber-300");
    const dot = pillEl.querySelector("span:first-child");
    if (dot) {
      dot.className = "w-2 h-2 rounded-full " + (ok ? "bg-emerald-500" : "bg-amber-500");
    }
    const txt = pillEl.querySelector(".pill-text");
    if (txt) txt.textContent = text;
  }

  function showError(msg) {
    const box = el("corel-composer-error");
    if (!box) return;
    if (!msg) {
      box.classList.add("hidden");
      box.textContent = "";
      return;
    }
    box.textContent = msg;
    box.classList.remove("hidden");
  }

  async function fetchStatus() {
    try {
      const resp = await fetch("/api/corel-studio/status");
      if (!resp.ok) return;
      const data = await resp.json();

      const gpu = data.gpu || {};
      if (gpu.cuda_available) {
        const shortName = (gpu.gpu_name || "GPU CUDA").replace(/^NVIDIA\s+GeForce\s+/i, "");
        const vram = gpu.vram_gb ? ` · ${gpu.vram_gb} GB` : "";
        setPill(el("corel-pill-gpu"), true, `${shortName}${vram}`);
      } else {
        setPill(el("corel-pill-gpu"), false, "CPU local");
      }

      const corel = data.corel || {};
      const vers = corel.versions_available || [];
      if (corel.installed) {
        const label = vers.length
          ? `CorelDRAW (${vers.map((v) => (v === "24" ? "2022" : `v${v}`)).join(" / ")})`
          : "CorelDRAW listo";
        setPill(el("corel-pill-app"), true, label);
      } else {
        setPill(el("corel-pill-app"), false, "CorelDRAW no detectado");
      }

      updateBridgeUI(corel);

      if (Array.isArray(data.tools) && data.tools.length) {
        const chips = el("corel-tool-chips");
        if (chips) {
          chips.innerHTML = data.tools
            .map((t) => {
              const isCorel = t.toLowerCase().includes("corel");
              const cls = isCorel
                ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                : "bg-blue-50 text-blue-800 border-blue-200";
              return `<span class="px-2.5 py-1 rounded-lg border text-[11px] font-bold ${cls}">${escapeHtml(t)}</span>`;
            })
            .join("");
        }
      }
    } catch (err) {
      console.error("Corel Studio status error:", err);
    }
  }

  function updateBridgeUI(corel, forceShowModal = false) {
    state.lastBridgeInfo = corel;
    const connected = Boolean(corel.antigravity_connected ?? corel.connected);
    const appRunning = Boolean(corel.antigravity_app_running ?? corel.app_running);
    const appInstalled = Boolean(corel.antigravity_app_installed ?? corel.app_installed ?? true);
    const banner = el("corel-bridge-banner");
    const bannerTitle = el("corel-bridge-banner-title");
    const bannerText = el("corel-bridge-banner-text");
    const btnOpen = el("corel-btn-open-agy");
    const btnCopy = el("corel-btn-copy-agy-cmd");
    const modal = el("corel-bridge-modal");
    const modalPill = el("corel-modal-live-pill");
    const modalLiveText = el("corel-modal-live-text");
    const step1Done = el("corel-modal-step1-done");
    const modalOpenBtn = el("corel-modal-open-agy");

    if (connected) {
      setPill(el("corel-pill-agent"), true, "Antigravity conectado");
      banner?.classList.add("hidden");
      modal?.classList.add("hidden");
      state.modalDismissedManually = false;
      return;
    }

    if (!appRunning) {
      setPill(el("corel-pill-agent"), false, "Abrir Antigravity");
      if (bannerTitle) bannerTitle.textContent = "Se necesita abrir la aplicación de Antigravity";
      if (bannerText) {
        bannerText.textContent =
          "Para enviar pedidos de diseño y desglose en la Pestaña 1, abre Antigravity y luego pulsa «Sincronizar puente». (Las pestañas 2 y 3 funcionan sin Antigravity).";
      }
      btnOpen?.classList.toggle("hidden", !appInstalled);
      btnCopy?.classList.add("hidden");

      if (modalPill) {
        modalPill.className = "px-4 py-2.5 rounded-2xl bg-amber-50 border border-amber-200 text-xs font-bold text-amber-900 flex items-center gap-2";
      }
      if (modalLiveText) {
        modalLiveText.textContent = "Estado actual: La aplicación Antigravity está cerrada. Empieza por el Paso 1.";
      }
      step1Done?.classList.add("hidden");
      modalOpenBtn?.classList.toggle("hidden", !appInstalled);
    } else {
      setPill(el("corel-pill-agent"), false, "Antigravity sin puente");
      if (bannerTitle) bannerTitle.textContent = "Antigravity está abierto, pero el puente aún no está enlazado";
      if (bannerText) {
        bannerText.textContent =
          "El servidor se abrió desde el Escritorio. Pide en Antigravity «Inicia el servidor de DEYsign pro con el puente activo» y luego pulsa «Sincronizar puente».";
      }
      btnOpen?.classList.add("hidden");
      btnCopy?.classList.remove("hidden");

      if (modalPill) {
        modalPill.className = "px-4 py-2.5 rounded-2xl bg-sky-50 border border-sky-200 text-xs font-bold text-sky-900 flex items-center gap-2";
      }
      if (modalLiveText) {
        modalLiveText.textContent = "Estado actual: ¡Antigravity ya está abierto! Solo sigue el Paso 2 y el Paso 3.";
      }
      step1Done?.classList.remove("hidden");
      modalOpenBtn?.classList.add("hidden");
    }

    banner?.classList.remove("hidden");
    if (forceShowModal || !state.modalDismissedManually) {
      modal?.classList.remove("hidden");
    }
  }

  async function handleSyncBridge() {
    const btns = [
      el("corel-btn-sync-bridge"),
      el("corel-btn-banner-sync"),
      el("corel-modal-sync"),
    ].filter(Boolean);
    btns.forEach((b) => {
      b.disabled = true;
      const lbl = b.querySelector(".sync-label");
      if (lbl) lbl.textContent = "Sincronizando...";
    });
    try {
      const resp = await fetch("/api/corel-studio/sync-bridge", { method: "POST" });
      const data = await resp.json();
      updateBridgeUI(data);
      await fetchStatus();
      if (data.connected) {
        window.mostrarAviso?.("✓ ¡Puente con Antigravity conectado! Ya puedes diseñar en CorelDRAW.", "ok");
      } else if (data.bridge_state === "app_closed") {
        window.mostrarAviso?.("Abre la aplicación de Antigravity primero (Paso 1) y vuelve a sincronizar.", "aviso");
      } else {
        window.mostrarAviso?.("Antigravity ya está abierto: pega la orden del Paso 2 en su chat y vuelve a sincronizar.", "aviso");
      }
    } catch (err) {
      window.mostrarAviso?.("No se pudo comprobar el puente con Antigravity.", "error");
    } finally {
      btns.forEach((b) => {
        b.disabled = false;
        const lbl = b.querySelector(".sync-label");
        if (lbl) lbl.textContent = b.id === "corel-modal-sync" ? "Sincronizar puente ahora" : "Sincronizar puente";
      });
    }
  }

  async function handleOpenAntigravity() {
    const btns = [el("corel-btn-open-agy"), el("corel-modal-open-agy")].filter(Boolean);
    btns.forEach((b) => (b.disabled = true));
    try {
      const resp = await fetch("/api/corel-studio/open-antigravity", { method: "POST" });
      const data = await resp.json();
      window.mostrarAviso?.(data.message || "Abriendo Antigravity...", data.ok ? "ok" : "error");
      setTimeout(() => fetchStatus(), 3500);
    } catch (err) {
      window.mostrarAviso?.("No se pudo iniciar Antigravity.", "error");
    } finally {
      btns.forEach((b) => (b.disabled = false));
    }
  }

  function handleCopyAntigravityCommand(triggerBtn) {
    const cmdText = "Inicia el servidor de DEYsign pro con el puente activo";
    const flashCopied = () => {
      if (triggerBtn && triggerBtn.id === "corel-modal-copy-cmd") {
        const orig = triggerBtn.textContent;
        triggerBtn.textContent = "✓ ¡Copiado!";
        triggerBtn.classList.remove("bg-slate-900", "hover:bg-slate-800");
        triggerBtn.classList.add("bg-emerald-600", "hover:bg-emerald-700");
        setTimeout(() => {
          triggerBtn.textContent = orig;
          triggerBtn.classList.remove("bg-emerald-600", "hover:bg-emerald-700");
          triggerBtn.classList.add("bg-slate-900", "hover:bg-slate-800");
        }, 2500);
      }
      window.mostrarAviso?.("✓ Mensaje copiado. Pégalo en el chat de Antigravity y presiona Enter.", "ok");
    };
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(cmdText).then(flashCopied, () => {
        window.mostrarAviso?.(`Pide en Antigravity: "${cmdText}"`, "aviso");
      });
    } else {
      window.mostrarAviso?.(`Pide en Antigravity: "${cmdText}"`, "aviso");
    }
  }

  function syncDestinationUI() {
    const dest = el("corel-select-dest")?.value || "coreldraw_new";
    el("corel-version-field")?.classList.toggle("hidden", dest === "layers_png");
  }

  function syncSizeUI() {
    const val = el("corel-select-size")?.value || "auto";
    el("corel-custom-cm-box")?.classList.toggle("hidden", val !== "custom_cm");
    syncSharedDimensions();
  }

  function syncSharedDimensions() {
    if (!window.TallerState) return;
    const val = el("corel-select-size")?.value || "auto";
    if (val === "custom_cm") {
      window.TallerState.ancho_cm = Math.max(5, parseFloat(el("corel-ancho-cm")?.value) || 300);
      window.TallerState.alto_cm = Math.max(5, parseFloat(el("corel-alto-cm")?.value) || 100);
    } else if (val === "300x100 cm") {
      window.TallerState.ancho_cm = 300;
      window.TallerState.alto_cm = 100;
    } else if (val === "A4 210x297mm") {
      window.TallerState.ancho_cm = 21;
      window.TallerState.alto_cm = 29.7;
    }
  }

  function getEffectiveSizePreset() {
    const val = el("corel-select-size")?.value || "auto";
    if (val === "custom_cm") {
      const w = Math.max(5, parseFloat(el("corel-ancho-cm")?.value) || 300);
      const h = Math.max(5, parseFloat(el("corel-alto-cm")?.value) || 100);
      return `${w}x${h} cm`;
    }
    return val;
  }

  function loadPreferences() {
    const dest = localStorage.getItem("lp_corel_dest");
    const ver = localStorage.getItem("lp_corel_ver");
    const size = localStorage.getItem("lp_corel_size");
    const speed = localStorage.getItem("lp_corel_speed");
    const selDest = el("corel-select-dest");
    const selVer = el("corel-select-version");
    const selSize = el("corel-select-size");
    const selSpeed = el("corel-select-speed");
    if (dest && selDest && [...selDest.options].some((o) => o.value === dest)) selDest.value = dest;
    if (ver && selVer && [...selVer.options].some((o) => o.value === ver)) selVer.value = ver;
    if (size && selSize && [...selSize.options].some((o) => o.value === size)) selSize.value = size;
    if (speed && selSpeed && [...selSpeed.options].some((o) => o.value === speed)) selSpeed.value = speed;
    syncDestinationUI();
    syncSizeUI();
  }

  function addFiles(fileList) {
    const accepted = [...fileList].filter(
      (f) => f && (f.type.startsWith("image/") || /\.(png|jpe?g|webp|bmp|tiff?)$/i.test(f.name || ""))
    );
    if (!accepted.length) return;
    for (const file of accepted) {
      state.pendingFiles.push({ file, previewUrl: URL.createObjectURL(file) });
    }
    renderPendingAttachments();
    showError("");
  }

  function removePendingFile(idx) {
    const item = state.pendingFiles[idx];
    if (item) {
      URL.revokeObjectURL(item.previewUrl);
      state.pendingFiles.splice(idx, 1);
    }
    renderPendingAttachments();
  }

  function clearPendingFiles() {
    for (const item of state.pendingFiles) {
      URL.revokeObjectURL(item.previewUrl);
    }
    state.pendingFiles = [];
    renderPendingAttachments();
  }

  function renderPendingAttachments() {
    const strip = el("corel-attachment-strip");
    if (!strip) return;
    if (!state.pendingFiles.length) {
      strip.classList.add("hidden");
      strip.innerHTML = "";
      return;
    }
    strip.classList.remove("hidden");
    strip.innerHTML = state.pendingFiles
      .map(
        (item, idx) => `
        <div class="relative w-16 h-16 rounded-xl overflow-hidden border-2 border-blue-300 bg-white checkerboard shadow-sm" title="${escapeHtml(item.file.name)}">
          <img src="${item.previewUrl}" alt="${escapeHtml(item.file.name)}" class="w-full h-full object-cover" />
          <button type="button" data-remove-idx="${idx}" aria-label="Quitar"
            class="absolute top-0.5 right-0.5 w-5 h-5 rounded-full bg-slate-900/85 hover:bg-rose-600 text-white text-xs font-black flex items-center justify-center">×</button>
        </div>`
      )
      .join("");
  }

  function openLightbox(url, name) {
    const lb = el("corel-lightbox");
    if (!lb) return;
    el("corel-lightbox-img").src = url;
    el("corel-lightbox-name").textContent = name || "Imagen";
    const dl = el("corel-lightbox-download");
    dl.href = url;
    dl.setAttribute("download", name || "imagen.png");
    lb.classList.remove("hidden");
  }

  function closeLightbox() {
    const lb = el("corel-lightbox");
    if (!lb) return;
    lb.classList.add("hidden");
    el("corel-lightbox-img").src = "";
  }

  function formatElapsed(createdAtSec) {
    if (!createdAtSec) return "";
    const diff = Math.max(0, Math.floor(Date.now() / 1000 - Number(createdAtSec)));
    const mins = Math.floor(diff / 60);
    const secs = diff % 60;
    return mins > 0 ? `${mins}m ${String(secs).padStart(2, "0")}s` : `${secs}s`;
  }

  function isRequestRunning(req) {
    if (req.studioStatus) {
      return req.studioStatus === "running" || req.studioStatus === "waiting_approval";
    }
    const s = String(req.runState || "").toUpperCase();
    return s !== "RUN_STATE_IDLE" && s !== "RUN_STATE_COMPLETED" && s !== "RUN_STATE_FAILED";
  }

  function renderChat(forceScroll = false) {
    const feed = el("corel-chat-feed");
    if (!feed) return;

    const sig = JSON.stringify(
      state.requests.map((r) => [
        r.requestId,
        r.studioStatus,
        r.liveStep,
        r.runState,
        r.resultText,
        r.previewUrl,
        (r.outputs || []).map((o) => o.url),
        isRequestRunning(r) ? Math.floor(Date.now() / 5000) : 0,
      ])
    );
    if (sig === state.lastSig && !forceScroll) return;

    const nearBottom = feed.scrollHeight - feed.scrollTop - feed.clientHeight < 120;
    state.lastSig = sig;

    const clearBtn = el("corel-btn-clear-chat");
    if (clearBtn) clearBtn.disabled = !state.requests.length;

    if (!state.requests.length) {
      feed.innerHTML = `
        <div class="h-full flex items-center justify-center p-4">
          <div class="max-w-lg w-full text-center bg-white border border-slate-200 rounded-3xl p-7 shadow-sm space-y-4">
            <span class="inline-block px-3 py-1 rounded-full bg-blue-50 text-blue-700 border border-blue-200 text-xs font-extrabold">
              Orquestador IA + CorelDRAW Directo
            </span>
            <h3 class="text-xl font-black text-slate-900">Envía tu primer pedido a CorelDRAW</h3>
            <p class="text-xs sm:text-sm text-slate-600">
              Adjunta o pega una imagen (<kbd class="px-1.5 py-0.5 bg-slate-100 border border-slate-300 rounded font-bold">Ctrl+V</kbd>) y dime qué necesitas.
              Antigravity usará tus IAs locales (RTX 3060) y armará el diseño editable directo en CorelDRAW.
            </p>
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-left pt-1">
              <div class="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-600">
                <strong class="block text-slate-900 mb-0.5">1. Sube o pega</strong>
                Flyers, letreros, fotos o referencias.
              </div>
              <div class="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-600">
                <strong class="block text-slate-900 mb-0.5">2. Pide el trabajo</strong>
                Desglosar capas, limpiar textos o crear nuevo.
              </div>
              <div class="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-600">
                <strong class="block text-slate-900 mb-0.5">3. Edita en Corel</strong>
                Capas limpias + texto nativo o ZIP de PNGs.
              </div>
            </div>
          </div>
        </div>
      `;
      return;
    }

    feed.innerHTML = state.requests
      .map((req) => {
        const running = isRequestRunning(req);
        const destLabel = DEST_LABELS[req.destination] || req.destination;
        const corelLabel =
          req.destination !== "layers_png"
            ? COREL_LABELS[req.corelVersion] || `Corel ${req.corelVersion}`
            : "";

        const inputsHtml = (req.inputs || []).length
          ? `<div class="flex flex-wrap gap-2 mt-2.5">
              ${req.inputs
                .map(
                  (inp) => `
                <div class="w-20 h-20 rounded-xl overflow-hidden border border-white/40 bg-white/10 cursor-zoom-in"
                     data-lightbox-url="${escapeHtml(inp.url)}" data-lightbox-name="${escapeHtml(inp.originalName)}">
                  <img src="${escapeHtml(inp.url)}" alt="${escapeHtml(inp.originalName)}" class="w-full h-full object-cover" loading="lazy" />
                </div>`
                )
                .join("")}
            </div>`
          : "";

        const waitingApproval = req.studioStatus === "waiting_approval";
        const elapsedTxt = running && req.createdAt ? ` · ${formatElapsed(req.createdAt)}` : "";
        const statusBadge = waitingApproval
          ? `<span class="inline-flex items-center gap-2 text-xs font-extrabold text-amber-700">
               <span class="w-2.5 h-2.5 rounded-full bg-amber-500 animate-pulse"></span>
               <span>Esperando tu aprobación en Antigravity (CorelDRAW)${elapsedTxt}</span>
             </span>`
          : running
          ? `<span class="inline-flex items-center gap-2 text-xs font-extrabold text-blue-700">
               <span class="w-2.5 h-2.5 rounded-full bg-blue-600 animate-ping"></span>
               <span>Antigravity trabajando (IAs / CorelDRAW)${elapsedTxt}</span>
             </span>`
          : `<span class="inline-flex items-center gap-1.5 text-xs font-extrabold text-emerald-700">
               <span>✓ Completado</span>
             </span>`;

        let bodyText = "";
        if (req.resultText) {
          bodyText = `<p class="text-sm text-slate-800 whitespace-pre-wrap break-words">${escapeHtml(req.resultText)}</p>`;
        } else if (waitingApproval) {
          bodyText = `<p class="text-xs text-amber-800 font-semibold">Abre Antigravity y aprueba la ejecución en CorelDRAW para que termine el armado.</p>`;
        } else if (running) {
          const stepNote = req.liveStep
            ? `<div class="mt-1.5 px-2.5 py-1.5 rounded-lg bg-blue-50 border border-blue-200 text-[11px] font-bold text-blue-900">Paso actual: ${escapeHtml(req.liveStep)}</div>`
            : "";
          bodyText = `<p class="text-xs text-slate-500">Inspeccionando imágenes, ejecutando recortes/limpieza en tu GPU y armando las capas en CorelDRAW...</p>${stepNote}`;
        } else {
          bodyText = `<p class="text-xs text-slate-500">Tarea finalizada en Antigravity.</p>`;
        }

        const previewHtml = req.previewUrl
          ? `<div class="mt-3 rounded-xl overflow-hidden border border-slate-300 checkerboard flex justify-center max-h-80 cursor-zoom-in"
                  data-lightbox-url="${escapeHtml(req.previewUrl)}" data-lightbox-name="preview.png">
               <img src="${escapeHtml(req.previewUrl)}" alt="Vista previa" class="max-h-80 object-contain" loading="lazy" />
             </div>`
          : "";

        const allOutputs = req.outputs || [];
        const galleryItems = allOutputs.filter((o) => o.name.toLowerCase() !== "preview.png");
        const outputsHtml = allOutputs.length
          ? `<div class="mt-3 pt-3 border-t border-slate-200 space-y-2.5">
              <div class="flex items-center justify-between gap-2">
                <span class="text-xs font-extrabold text-slate-600">Archivos generados (${allOutputs.length})</span>
                ${
                  req.hasZip
                    ? `<a href="/api/corel-studio/requests/${escapeHtml(req.requestId)}/download.zip" download
                         class="px-3 py-1.5 rounded-lg bg-blue-700 hover:bg-blue-800 text-white text-xs font-extrabold shadow-sm">
                         Descargar todo (.ZIP)
                       </a>`
                    : ""
                }
              </div>
              ${
                galleryItems.length
                  ? `<div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2.5">
                      ${galleryItems
                        .map((o) => {
                          const thumb = o.isImage
                            ? `<div class="h-20 checkerboard flex items-center justify-center cursor-zoom-in overflow-hidden p-1"
                                    data-lightbox-url="${escapeHtml(o.url)}" data-lightbox-name="${escapeHtml(o.name)}">
                                 <img src="${escapeHtml(o.url)}" alt="${escapeHtml(o.name)}" class="max-h-full max-w-full object-contain" loading="lazy" />
                               </div>`
                            : `<a href="${escapeHtml(o.url)}" download class="h-20 bg-slate-100 flex items-center justify-center text-xs font-black text-slate-600">
                                 ${escapeHtml(o.name.split(".").pop().toUpperCase())}
                               </a>`;
                          return `
                            <div class="rounded-xl border border-slate-200 bg-white overflow-hidden flex flex-col">
                              ${thumb}
                              <div class="px-2 py-1.5 flex items-center justify-between gap-1 border-t border-slate-100">
                                <span class="text-[11px] font-semibold text-slate-600 truncate" title="${escapeHtml(o.name)}">${escapeHtml(o.name)}</span>
                                <a href="${escapeHtml(o.url)}" download class="text-blue-700 hover:text-blue-900 font-black text-xs shrink-0" title="Descargar">↓</a>
                              </div>
                            </div>
                          `;
                        })
                        .join("")}
                    </div>`
                  : ""
              }
            </div>`
          : "";

        return `
          <article class="space-y-2.5" data-req-id="${escapeHtml(req.requestId)}">
            <!-- Mensaje del usuario -->
            <div class="flex justify-end">
              <div class="max-w-[88%] rounded-2xl rounded-tr-sm bg-blue-700 text-white px-4 py-3 shadow-sm">
                <div class="flex flex-wrap items-center gap-1.5 text-[11px] text-blue-100 mb-1.5">
                  <span class="font-bold">Tú · ${escapeHtml(req.createdLabel || "")}</span>
                  <span class="px-2 py-0.5 rounded bg-white/15 font-semibold">${escapeHtml(destLabel)}</span>
                  ${corelLabel ? `<span class="px-2 py-0.5 rounded bg-white/15 font-semibold">${escapeHtml(corelLabel)}</span>` : ""}
                  ${req.sizePreset && req.sizePreset !== "auto" ? `<span class="px-2 py-0.5 rounded bg-white/15 font-semibold">${escapeHtml(req.sizePreset)}</span>` : ""}
                  ${req.vectorizeGraphics ? `<span class="px-2 py-0.5 rounded bg-white/15 font-semibold">Vectores 1-clic</span>` : ""}
                  ${req.upscaleImages ? `<span class="px-2 py-0.5 rounded bg-emerald-400/25 font-semibold">Upscayl HD</span>` : ""}
                </div>
                <p class="text-sm whitespace-pre-wrap break-words font-medium">${escapeHtml(req.message)}</p>
                ${inputsHtml}
              </div>
            </div>

            <!-- Respuesta de Antigravity -->
            <div class="flex justify-start">
              <div class="w-full rounded-2xl rounded-tl-sm bg-white border border-slate-200 px-4 py-3.5 shadow-sm">
                <div class="flex items-center justify-between gap-2 mb-2">
                  ${statusBadge}
                  <button type="button" data-delete-id="${escapeHtml(req.requestId)}"
                    class="px-2 py-1 rounded-lg text-[11px] font-bold text-slate-400 hover:text-rose-700 hover:bg-rose-50 transition">
                    Eliminar
                  </button>
                </div>
                ${bodyText}
                ${previewHtml}
                ${outputsHtml}
              </div>
            </div>
          </article>
        `;
      })
      .join("");

    if (forceScroll || nearBottom) {
      feed.scrollTop = feed.scrollHeight;
    }
  }

  async function fetchRequests(forceScroll = false) {
    try {
      const resp = await fetch("/api/corel-studio/requests");
      if (!resp.ok) return;
      const data = await resp.json();
      const items = data.requests || [];

      for (const r of items) {
        if (isRequestRunning(r)) {
          state.activeIdsSeenRunning.add(r.requestId);
        } else if (state.activeIdsSeenRunning.has(r.requestId)) {
          state.activeIdsSeenRunning.delete(r.requestId);
          window.mostrarAviso?.("¡Antigravity terminó tu pedido de CorelDRAW!", "ok");
        }
      }

      state.requests = items;
      renderChat(forceScroll);
      schedulePolling();
    } catch (err) {
      console.error("Corel Studio requests error:", err);
    }
  }

  function schedulePolling() {
    if (state.pollTimer) {
      clearTimeout(state.pollTimer);
      state.pollTimer = null;
    }
    const hasRunning = state.requests.some(isRequestRunning);
    state.pollTimer = setTimeout(() => fetchRequests(false), hasRunning ? 2500 : 12000);
  }

  function autoResize() {
    const ta = el("corel-prompt-input");
    if (!ta) return;
    ta.style.height = "auto";
    ta.style.height = `${Math.min(ta.scrollHeight, 144)}px`;
  }

  async function handleSend(e) {
    if (e) e.preventDefault();
    if (state.sending) return;

    const ta = el("corel-prompt-input");
    const btn = el("corel-btn-send");
    const message = (ta?.value || "").trim();

    if (!message && !state.pendingFiles.length) {
      showError("Escribe qué diseño quieres hacer o adjunta al menos una imagen.");
      return;
    }

    showError("");
    state.sending = true;
    if (btn) {
      btn.disabled = true;
      const lbl = btn.querySelector(".corel-send-label");
      if (lbl) lbl.textContent = "Enviando...";
    }

    try {
      const fd = new FormData();
      fd.append("message", message);
      fd.append("destination", el("corel-select-dest")?.value || "coreldraw_new");
      fd.append("corel_version", el("corel-select-version")?.value || "24");
      fd.append("size_preset", getEffectiveSizePreset());
      fd.append("vectorize_graphics", el("corel-chk-vectorize")?.checked ? "true" : "false");
      fd.append("upscale_images", el("corel-chk-upscale")?.checked ? "true" : "false");
      fd.append("upscale_model", el("corel-select-upscale-model")?.value || "upscayl-standard-4x");
      fd.append("speed_mode", el("corel-select-speed")?.value || "fast");
      for (const item of state.pendingFiles) {
        fd.append("files", item.file, item.file.name || "imagen.png");
      }

      const resp = await fetch("/api/corel-studio/requests", { method: "POST", body: fd });
      const data = await resp.json();
      if (!resp.ok) {
        throw new Error(data.detail || `Error HTTP ${resp.status}`);
      }

      if (ta) ta.value = "";
      autoResize();
      clearPendingFiles();

      state.activeIdsSeenRunning.add(data.requestId);
      state.requests.push(data);
      renderChat(true);
      schedulePolling();
      window.mostrarAviso?.("Pedido enviado a Antigravity + CorelDRAW.", "ok");
    } catch (err) {
      showError(err.message || "No se pudo enviar el pedido.");
    } finally {
      state.sending = false;
      if (btn) {
        btn.disabled = false;
        const lbl = btn.querySelector(".corel-send-label");
        if (lbl) lbl.textContent = "Enviar";
      }
    }
  }

  async function handleDelete(reqId) {
    try {
      const resp = await fetch(`/api/corel-studio/requests/${encodeURIComponent(reqId)}`, {
        method: "DELETE",
      });
      if (resp.ok) {
        state.requests = state.requests.filter((r) => r.requestId !== reqId);
        renderChat(false);
      }
    } catch (err) {
      console.error("Delete request failed:", err);
    }
  }

  async function handleClearChat() {
    if (!state.requests.length) {
      window.mostrarAviso?.("El chat ya está limpio.", "aviso");
      return;
    }
    const ok = window.confirm(
      "¿Limpiar todo el chat?\n\nSe borrará el historial de pedidos visibles en esta pantalla para empezar en limpio."
    );
    if (!ok) return;

    const btn = el("corel-btn-clear-chat");
    if (btn) btn.disabled = true;
    try {
      const resp = await fetch("/api/corel-studio/requests", { method: "DELETE" });
      if (!resp.ok) throw new Error("No se pudo limpiar el chat.");
      state.requests = [];
      state.activeIdsSeenRunning.clear();
      state.lastSig = "";
      renderChat(true);
      window.mostrarAviso?.("✓ Chat limpiado correctamente.", "ok");
    } catch (err) {
      window.mostrarAviso?.(err.message || "No se pudo limpiar el chat.", "error");
    } finally {
      if (btn) btn.disabled = !state.requests.length;
    }
  }

  // API pública para conectar con Pestaña 2 (Fotos) y Pestaña 4 (Estilos)
  window.adjuntarImagenEnCorelIA = async function (fuenteImg, nombreArchivo = "imagen_taller.png", notaPrompt = "") {
    try {
      if (!fuenteImg) return;
      let file;
      if (fuenteImg instanceof File) {
        file = fuenteImg;
      } else {
        const resp = await fetch(fuenteImg);
        const blob = await resp.blob();
        file = new File([blob], nombreArchivo, { type: blob.type || "image/png" });
      }
      addFiles([file]);
      const ta = el("corel-prompt-input");
      if (ta && notaPrompt && !ta.value.trim()) {
        ta.value = notaPrompt;
        autoResize();
      }
      window.cambiarPestana?.("tab-corel-ia");
      ta?.focus();
      window.mostrarAviso?.("Imagen adjuntada al Estudio IA + CorelDRAW.", "ok");
    } catch (err) {
      window.mostrarAviso?.("No se pudo adjuntar la imagen al Estudio Corel IA.", "error");
    }
  };

  window.insertarEstiloEnCorelIA = function (est) {
    if (!est) return;
    const ta = el("corel-prompt-input");
    const nota =
      `Usar estilo guardado "${est.nombre}": ` +
      `Fondo ${est.color_fondo}, Texto ${est.color_texto}, Acento ${est.color_acento}, ` +
      `Tipografía ${est.tipografia}, Marco ${est.marco}.`;
    if (ta) {
      ta.value = ta.value.trim() ? `${ta.value.trim()}\n${nota}` : nota;
      autoResize();
    }
    window.cambiarPestana?.("tab-corel-ia");
    ta?.focus();
    window.mostrarAviso?.(`Estilo "${est.nombre}" cargado en el prompt de CorelDRAW.`, "ok");
  };

  window.inicializarTabCorelIA = function () {
    loadPreferences();
    fetchStatus();
    fetchRequests(true);

    el("corel-select-dest")?.addEventListener("change", (e) => {
      localStorage.setItem("lp_corel_dest", e.target.value);
      syncDestinationUI();
    });
    el("corel-select-version")?.addEventListener("change", (e) => {
      localStorage.setItem("lp_corel_ver", e.target.value);
    });
    el("corel-select-size")?.addEventListener("change", (e) => {
      localStorage.setItem("lp_corel_size", e.target.value);
      syncSizeUI();
    });
    el("corel-select-speed")?.addEventListener("change", (e) => {
      localStorage.setItem("lp_corel_speed", e.target.value);
    });
    el("corel-chk-upscale")?.addEventListener("change", (e) => {
      el("corel-select-upscale-model")?.classList.toggle("hidden", !e.target.checked);
    });
    el("corel-ancho-cm")?.addEventListener("input", syncSharedDimensions);
    el("corel-alto-cm")?.addEventListener("input", syncSharedDimensions);

    el("corel-quick-actions")?.addEventListener("click", (e) => {
      const btn = e.target.closest(".corel-quick-btn");
      if (!btn) return;
      const dest = btn.dataset.dest;
      if (dest && el("corel-select-dest")) {
        el("corel-select-dest").value = dest;
        localStorage.setItem("lp_corel_dest", dest);
        syncDestinationUI();
      }
      const ta = el("corel-prompt-input");
      if (ta) {
        const prompt = btn.dataset.prompt || "";
        ta.value = prompt;
        autoResize();
        ta.focus();
        ta.setSelectionRange(prompt.length, prompt.length);
      }
    });

    el("corel-btn-attach")?.addEventListener("click", () => el("corel-file-input")?.click());
    el("corel-file-input")?.addEventListener("change", (e) => {
      if (e.target.files?.length) {
        addFiles(e.target.files);
        e.target.value = "";
      }
    });

    el("corel-attachment-strip")?.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-remove-idx]");
      if (!btn) return;
      removePendingFile(Number(btn.dataset.removeIdx));
    });

    el("corel-prompt-input")?.addEventListener("input", autoResize);
    el("corel-prompt-input")?.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        handleSend();
      }
    });

    el("corel-composer-form")?.addEventListener("submit", handleSend);
    el("corel-btn-refresh")?.addEventListener("click", () => {
      fetchStatus();
      fetchRequests(false);
    });
    el("corel-btn-clear-chat")?.addEventListener("click", handleClearChat);
    el("corel-btn-sync-bridge")?.addEventListener("click", handleSyncBridge);
    el("corel-btn-banner-sync")?.addEventListener("click", handleSyncBridge);
    el("corel-modal-sync")?.addEventListener("click", handleSyncBridge);
    el("corel-btn-open-agy")?.addEventListener("click", handleOpenAntigravity);
    el("corel-modal-open-agy")?.addEventListener("click", handleOpenAntigravity);
    el("corel-btn-copy-agy-cmd")?.addEventListener("click", (e) => handleCopyAntigravityCommand(e.currentTarget));
    el("corel-modal-copy-cmd")?.addEventListener("click", (e) => handleCopyAntigravityCommand(e.currentTarget));
    el("corel-modal-dismiss")?.addEventListener("click", () => {
      state.modalDismissedManually = true;
      el("corel-bridge-modal")?.classList.add("hidden");
    });
    el("corel-btn-show-guide")?.addEventListener("click", () => {
      state.modalDismissedManually = false;
      if (state.lastBridgeInfo) {
        updateBridgeUI(state.lastBridgeInfo, true);
      } else {
        el("corel-bridge-modal")?.classList.remove("hidden");
      }
    });

    // Al volver a entrar a Pestaña 1, comprobar estado de Antigravity y mostrar la ventana guía si sigue desconectado
    document.querySelector('[data-tab-target="tab-corel-ia"]')?.addEventListener("click", () => {
      state.modalDismissedManually = false;
      fetchStatus();
    });

    el("corel-chat-feed")?.addEventListener("click", (e) => {
      const del = e.target.closest("[data-delete-id]");
      if (del) {
        handleDelete(del.dataset.deleteId);
        return;
      }
      const lb = e.target.closest("[data-lightbox-url]");
      if (lb) {
        openLightbox(lb.dataset.lightboxUrl, lb.dataset.lightboxName);
      }
    });

    // Pegar imágenes con Ctrl+V solo cuando la Pestaña 1 está visible
    window.addEventListener("paste", (e) => {
      if (!isTabVisible()) return;
      const items = e.clipboardData?.items;
      if (!items) return;
      const files = [];
      for (const item of items) {
        if (item.kind === "file" && item.type.startsWith("image/")) {
          const f = item.getAsFile();
          if (f) files.push(f);
        }
      }
      if (files.length) {
        addFiles(files);
        window.mostrarAviso?.("Imagen pegada en Estudio IA + CorelDRAW.", "ok");
      }
    });

    // Drag & Drop solo cuando la Pestaña 1 está visible
    let dragCounter = 0;
    const overlay = el("corel-drop-overlay");
    window.addEventListener("dragenter", (e) => {
      if (!isTabVisible()) return;
      e.preventDefault();
      dragCounter += 1;
      overlay?.classList.remove("hidden");
    });
    window.addEventListener("dragover", (e) => {
      if (!isTabVisible()) return;
      e.preventDefault();
    });
    window.addEventListener("dragleave", (e) => {
      if (!isTabVisible()) return;
      e.preventDefault();
      dragCounter = Math.max(0, dragCounter - 1);
      if (dragCounter === 0) overlay?.classList.add("hidden");
    });
    window.addEventListener("drop", (e) => {
      if (!isTabVisible()) return;
      e.preventDefault();
      dragCounter = 0;
      overlay?.classList.add("hidden");
      if (e.dataTransfer?.files?.length) {
        addFiles(e.dataTransfer.files);
      }
    });

    el("corel-lightbox-close")?.addEventListener("click", closeLightbox);
    el("corel-lightbox")?.addEventListener("click", (e) => {
      if (e.target === el("corel-lightbox")) closeLightbox();
    });
    window.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !el("corel-lightbox")?.classList.contains("hidden")) {
        closeLightbox();
      }
    });
  };
})();
