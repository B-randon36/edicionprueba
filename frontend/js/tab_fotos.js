/**
 * Pestaña 2 (Guiada Paso 1 -> Paso 2 -> Carga en Vivo -> ¡Ya Terminó!):
 * - Controlador central de Progreso en Vivo y Pantalla de Finalizado (window.TallerProgreso)
 * - Zona grande de subida + tarjeta compacta de foto activa + soporte Ctrl+V
 * - Recortador visual de área deseada
 * - Quitar fondo (IA Alta Precisión + Modo Logo) + Super-Resolución Real-ESRGAN + CMYK
 */

(function () {
  let archivoOriginal = null;
  let archivoRespaldoSinRecorte = null;
  let originalDataUrl = "";
  let procesadaBase64 = "";
  let sinFondoCacheBase64 = "";
  let accionActiva = "quitar_fondo"; // quitar_fondo | mejorar_calidad | recrear_ia | solo_canva | crear_texto_ia
  let cropRect = null;

  // =========================================================================
  // CONTROLADOR CENTRAL DE CARGA EN VIVO Y AVISO DE "¡YA TERMINÓ!"
  // =========================================================================
  const TITULO_ORIGINAL_DOC = document.title;
  let timerProgreso = null;
  let inicioTs = 0;

  function sonarCampanaSuaveExito() {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      const notas = [
        { freq: 523.25, start: 0, dur: 0.14 },
        { freq: 659.25, start: 0.14, dur: 0.24 }
      ];
      notas.forEach((n) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = "sine";
        osc.frequency.value = n.freq;
        gain.gain.setValueAtTime(0.08, ctx.currentTime + n.start);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + n.start + n.dur);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(ctx.currentTime + n.start);
        osc.stop(ctx.currentTime + n.start + n.dur);
      });
    } catch (e) {
      // Silencioso si el navegador bloquea audio automático
    }
  }

  window.addEventListener("pointerdown", () => {
    if (document.title !== TITULO_ORIGINAL_DOC) {
      document.title = TITULO_ORIGINAL_DOC;
    }
  });

  window.TallerProgreso = {
    iniciar({ titulo, subtitulo, segundosEstimados = 15, etapas = [] }) {
      clearInterval(timerProgreso);
      inicioTs = Date.now();
      document.title = "Procesando... - Letreros Pro";

      const panelCarga = document.getElementById("panel-carga-proceso");
      const panelExito = document.getElementById("panel-terminado-exito");
      const elTit = document.getElementById("carga-titulo");
      const elSub = document.getElementById("carga-subtitulo");
      const elCron = document.getElementById("carga-cronometro");
      const elBarra = document.getElementById("carga-barra-relleno");
      const elPct = document.getElementById("carga-porcentaje-texto");
      const elEtapa = document.getElementById("carga-etapa-texto");

      panelExito?.classList.add("hidden");
      panelCarga?.classList.remove("hidden");

      if (elTit) elTit.textContent = titulo || "Trabajando en tu imagen... Por favor espera";
      if (elSub) elSub.textContent = subtitulo || "No cierres esta ventana mientras termina.";
      if (elCron) elCron.textContent = "0s";
      if (elBarra) elBarra.style.width = "8%";
      if (elPct) elPct.textContent = "8%";
      if (elEtapa) elEtapa.textContent = etapas[0]?.texto || "Iniciando proceso...";

      panelCarga?.scrollIntoView({ behavior: "smooth", block: "center" });

      timerProgreso = setInterval(() => {
        const seg = Math.floor((Date.now() - inicioTs) / 1000);
        if (elCron) elCron.textContent = `${seg}s`;

        // Progreso asintótico suave hasta 94% mientras espera confirmación real
        const ratio = seg / Math.max(3, segundosEstimados);
        const pct = Math.min(94, Math.max(8, Math.round(94 * (1 - Math.exp(-1.7 * ratio)))));
        if (elBarra) elBarra.style.width = `${pct}%`;
        if (elPct) elPct.textContent = `${pct}%`;

        if (etapas.length > 0 && elEtapa) {
          let actual = etapas[0].texto;
          for (const et of etapas) {
            if (seg >= et.desdeSeg) actual = et.texto;
          }
          elEtapa.textContent = actual;
        }
      }, 600);
    },

    finalizarLocal({ titulo, subtitulo }) {
      clearInterval(timerProgreso);
      const segTotal = Math.max(1, Math.round((Date.now() - inicioTs) / 1000));
      document.getElementById("panel-carga-proceso")?.classList.add("hidden");

      const panelExito = document.getElementById("panel-terminado-exito");
      const panelLocal = document.getElementById("foto-panel-resultado");
      const panelIA = document.getElementById("ia-canva-panel-resultado");

      document.getElementById("exito-titulo").textContent = titulo || "¡YA TERMINÓ! Tu imagen está lista";
      document.getElementById("exito-subtitulo").textContent = subtitulo || "Compara el resultado abajo y haz clic en el botón que necesites descargar.";
      document.getElementById("exito-tiempo-badge").textContent = `Listo en ${segTotal} seg`;

      panelIA?.classList.add("hidden");
      panelLocal?.classList.remove("hidden");
      panelExito?.classList.remove("hidden");

      document.title = "(LISTO) ¡Ya terminó! - Letreros Pro";
      sonarCampanaSuaveExito();
      panelExito?.scrollIntoView({ behavior: "smooth", block: "center" });
    },

    finalizarIACanva(trabajo) {
      clearInterval(timerProgreso);
      const segTotal = Math.max(1, Math.round((Date.now() - inicioTs) / 1000));
      document.getElementById("panel-carga-proceso")?.classList.add("hidden");

      const panelExito = document.getElementById("panel-terminado-exito");
      const panelLocal = document.getElementById("foto-panel-resultado");
      const panelIA = document.getElementById("ia-canva-panel-resultado");

      document.getElementById("exito-titulo").textContent = "¡YA TERMINÓ! Tu diseño editable en Canva está listo";
      document.getElementById("exito-subtitulo").textContent =
        trabajo.detalle || "Haz clic abajo para abrirlo y editar letras, objetos y fondo en Canva.";
      document.getElementById("exito-tiempo-badge").textContent = `Listo en ${segTotal} seg`;

      const imgEl = document.getElementById("exito-ia-img");
      const urlPreview = trabajo.imagen_generada || trabajo.archivo_origen || "";
      if (imgEl) {
        if (urlPreview) {
          imgEl.src = urlPreview;
          imgEl.classList.remove("hidden");
        } else {
          imgEl.classList.add("hidden");
        }
      }

      const safeFile = (trabajo.titulo || "diseno").replace(/[^a-zA-Z0-9_-]/g, "_");
      document.getElementById("exito-ia-nombre").textContent = trabajo.titulo || "Diseño Listo";
      document.getElementById("exito-ia-detalle").textContent = trabajo.edit_url
        ? "Las capas de texto, objetos y fondo ya están separadas en tu cuenta de Canva listas para editar."
        : "La imagen limpia en alta resolución fue generada con éxito.";

      const boxBtns = document.getElementById("exito-ia-botones");
      if (boxBtns) {
        const htmlBtns = [];
        if (trabajo.edit_url) {
          htmlBtns.push(`
            <a href="${trabajo.edit_url}" target="_blank" rel="noopener noreferrer"
              class="py-4 px-8 rounded-2xl bg-teal-600 hover:bg-teal-700 text-white font-black text-base sm:text-lg shadow-lg transition inline-flex items-center gap-2.5">
              ${window.uiIcon('externalLink', 'w-5 h-5')}<span>ABRIR Y EDITAR EN CANVA</span>
            </a>
          `);
        }
        if (trabajo.imagen_generada) {
          htmlBtns.push(`
            <a href="${trabajo.imagen_generada}" download="${safeFile}.png"
              class="py-3.5 px-5 rounded-2xl bg-indigo-700 hover:bg-indigo-800 text-white font-black text-sm shadow-lg transition inline-flex items-center gap-2">
              ${window.uiIcon('download', 'w-5 h-5')}<span>Descargar PNG Limpio</span>
            </a>
            <button type="button" id="btn-exito-usar-como-fondo"
              class="py-3.5 px-5 rounded-2xl bg-emerald-600 hover:bg-emerald-700 text-white font-black text-sm shadow-lg transition inline-flex items-center gap-2">
              ${window.uiIcon('image', 'w-5 h-5')}<span>Usar como Fondo en Pestaña 1</span>
            </button>
            <button type="button" id="btn-exito-usar-arriba"
              class="py-3.5 px-5 rounded-2xl bg-blue-100 hover:bg-blue-200 text-blue-950 font-extrabold text-sm border border-blue-300 transition inline-flex items-center gap-2">
              ${window.uiIcon('eraser', 'w-4 h-4')}<span>Quitarle Fondo o Pasar a CMYK</span>
            </button>
          `);
          if (!trabajo.edit_url) {
            htmlBtns.push(`
              <button type="button" id="btn-exito-desglosar-canva"
                class="py-3.5 px-5 rounded-2xl bg-teal-600 hover:bg-teal-700 text-white font-black text-sm shadow-lg transition inline-flex items-center gap-2">
                ${window.uiIcon('layers', 'w-5 h-5')}<span>Desglosar en Canva</span>
              </button>
            `);
          }
        }
        boxBtns.innerHTML = htmlBtns.join("");

        document.getElementById("btn-exito-usar-como-fondo")?.addEventListener("click", () => {
          window.recibirFondoDesdeFotos?.(trabajo.imagen_generada);
        });
        document.getElementById("btn-exito-usar-arriba")?.addEventListener("click", () => {
          window.cargarImagenDesdeUrlEnTabFotos(trabajo.imagen_generada, `${trabajo.titulo || "ia"}.png`);
          seleccionarAccionTaller("quitar_fondo");
        });
        document.getElementById("btn-exito-desglosar-canva")?.addEventListener("click", () => {
          window.desglosarUrlEnCanvaDirecto?.(trabajo.imagen_generada, trabajo.titulo);
        });
      }

      panelLocal?.classList.add("hidden");
      panelIA?.classList.remove("hidden");
      panelExito?.classList.remove("hidden");

      document.title = "(LISTO) ¡Ya terminó! - Letreros Pro";
      sonarCampanaSuaveExito();
      panelExito?.scrollIntoView({ behavior: "smooth", block: "center" });
    },

    cancelarConError(mensaje) {
      clearInterval(timerProgreso);
      document.title = TITULO_ORIGINAL_DOC;
      document.getElementById("panel-carga-proceso")?.classList.add("hidden");
      window.mostrarAviso(mensaje || "Ocurrió un problema durante el proceso.", "error");
    }
  };

  // =========================================================================
  // NAVEGACIÓN DE LAS 5 TARJETAS GUIADAS (PASO 2)
  // =========================================================================
  function seleccionarAccionTaller(accion) {
    accionActiva = accion;
    document.querySelectorAll(".btn-accion-taller").forEach((b) => {
      b.classList.toggle("accion-card-active", b.dataset.accionTaller === accion);
    });

    const subLocal = document.getElementById("subpanel-local-proceso");
    const subIA = document.getElementById("subpanel-ia-proceso");
    const subCanva = document.getElementById("subpanel-canva-proceso");
    const opQuita = document.getElementById("bloque-opciones-quitafondo");
    const opRes = document.getElementById("bloque-opciones-resolucion");
    const btnProc = document.getElementById("btn-procesar-foto");
    const chkFondo = document.getElementById("chk-quitar-fondo");

    subLocal?.classList.add("hidden");
    subIA?.classList.add("hidden");
    subCanva?.classList.add("hidden");

    if (accion === "quitar_fondo") {
      subLocal?.classList.remove("hidden");
      opQuita?.classList.remove("hidden");
      opRes?.classList.add("hidden");
      if (chkFondo) chkFondo.checked = true;
      // En modo quitar fondo rápido usar escala x1 por defecto
      const r1 = document.querySelector('input[name="escala-foto"][value="1"]');
      if (r1) r1.checked = true;
      if (btnProc) window.setBtnIcon(btnProc, "eraser", "Quitar Fondo Ahora", "w-6 h-6");
    } else if (accion === "mejorar_calidad") {
      subLocal?.classList.remove("hidden");
      opQuita?.classList.add("hidden");
      opRes?.classList.remove("hidden");
      const r2 = document.querySelector('input[name="escala-foto"][value="2"]');
      if (r2) r2.checked = true;
      if (btnProc) window.setBtnIcon(btnProc, "zoomIn", "Mejorar Nitidez y Calidad Ahora", "w-6 h-6");
    } else if (accion === "recrear_ia") {
      subIA?.classList.remove("hidden");
      if (window.configurarModoSubpanelIA) window.configurarModoSubpanelIA("recrear_recorte");
    } else if (accion === "crear_texto_ia") {
      subIA?.classList.remove("hidden");
      if (window.configurarModoSubpanelIA) window.configurarModoSubpanelIA("crear_desde_texto");
    } else if (accion === "desglose_local" || accion === "solo_canva") {
      subCanva?.classList.remove("hidden");
    }
  }
  window.seleccionarAccionTaller = seleccionarAccionTaller;

  // =========================================================================
  // SUBIDA Y RECORTE VISUAL (PASO 1)
  // =========================================================================
  function actualizarSlider(valor) {
    const pct = Math.max(0, Math.min(100, Number(valor)));
    const clipAntes = document.getElementById("clip-antes");
    const linea = document.getElementById("linea-comparador");
    const slider = document.getElementById("slider-comparador");
    if (clipAntes) clipAntes.style.clipPath = `inset(0 ${100 - pct}% 0 0)`;
    if (linea) linea.style.left = `${pct}%`;
    if (slider && Number(slider.value) !== pct) slider.value = pct;
  }

  function cargarArchivoLocal(file, conservarRespaldo = false) {
    if (!file) return;
    if (!conservarRespaldo) {
      archivoRespaldoSinRecorte = null;
      document.getElementById("btn-deshacer-recorte")?.classList.add("hidden");
    }
    archivoOriginal = file;
    procesadaBase64 = "";
    sinFondoCacheBase64 = "";

    document.getElementById("panel-recorte-zona")?.classList.add("hidden");

    const reader = new FileReader();
    reader.onload = function (ev) {
      originalDataUrl = ev.target.result;

      // Mostrar barra compacta de foto cargada en Paso 1
      document.getElementById("foto-dropzone")?.classList.add("hidden");
      const barraCargada = document.getElementById("barra-foto-cargada");
      barraCargada?.classList.remove("hidden");

      const thumb = document.getElementById("thumb-foto-activa");
      if (thumb) thumb.src = originalDataUrl;

      const badge = document.getElementById("foto-archivo-badge");
      if (badge) {
        badge.textContent = conservarRespaldo
          ? `Parte recortada lista: ${file.name}`
          : `Imagen cargada: ${file.name}`;
      }

      const imgAntes = document.getElementById("img-antes");
      const imgDespues = document.getElementById("img-despues");
      if (imgAntes) imgAntes.src = originalDataUrl;
      if (imgDespues) imgDespues.src = originalDataUrl;

      const probe = new Image();
      probe.onload = function () {
        const dimEl = document.getElementById("foto-dimensiones-origen");
        if (dimEl) dimEl.textContent = `Tamaño: ${probe.width} × ${probe.height} píxeles`;
      };
      probe.src = originalDataUrl;
      actualizarSlider(50);
    };
    reader.readAsDataURL(file);
  }

  window.cargarImagenDesdeUrlEnTabFotos = async function (url, nombreSugerido) {
    try {
      const resp = await fetch(url);
      const blob = await resp.blob();
      const file = new File([blob], nombreSugerido || "imagen_ia.png", { type: blob.type || "image/png" });
      cargarArchivoLocal(file, false);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      window.mostrarAviso("No se pudo cargar la imagen.", "error");
    }
  };

  function inicializarRecortadorVisual() {
    const btnAbrir = document.getElementById("btn-abrir-recortador");
    const btnDeshacer = document.getElementById("btn-deshacer-recorte");
    const panel = document.getElementById("panel-recorte-zona");
    const stage = document.getElementById("crop-stage");
    const imgCrop = document.getElementById("img-crop-source");
    const box = document.getElementById("crop-box");
    const lblDim = document.getElementById("lbl-dimension-recorte");
    const btnAplicar = document.getElementById("btn-aplicar-recorte-zona");
    const btnCancelar = document.getElementById("btn-cancelar-recorte-zona");

    if (!btnAbrir || !panel || !stage || !imgCrop || !box) return;

    function dibujarCaja() {
      if (!cropRect || cropRect.w < 6 || cropRect.h < 6) {
        box.classList.add("hidden");
        return;
      }
      box.classList.remove("hidden");
      box.style.left = `${cropRect.x}px`;
      box.style.top = `${cropRect.y}px`;
      box.style.width = `${cropRect.w}px`;
      box.style.height = `${cropRect.h}px`;

      if (lblDim && imgCrop.clientWidth > 0) {
        const scaleX = imgCrop.naturalWidth / imgCrop.clientWidth;
        const scaleY = imgCrop.naturalHeight / imgCrop.clientHeight;
        lblDim.textContent = `Recorte: ${Math.round(cropRect.w * scaleX)} × ${Math.round(cropRect.h * scaleY)} px`;
      }
    }

    btnAbrir.addEventListener("click", () => {
      if (!originalDataUrl) return;
      imgCrop.onload = () => {
        const w = imgCrop.clientWidth;
        const h = imgCrop.clientHeight;
        cropRect = {
          x: Math.round(w * 0.12),
          y: Math.round(h * 0.18),
          w: Math.round(w * 0.76),
          h: Math.round(h * 0.50)
        };
        dibujarCaja();
      };
      imgCrop.src = originalDataUrl;
      panel.classList.remove("hidden");
      panel.scrollIntoView({ behavior: "smooth", block: "center" });
    });

    btnCancelar?.addEventListener("click", () => panel.classList.add("hidden"));

    let arrastrando = false;
    let startX = 0;
    let startY = 0;
    const posRel = (cx, cy) => {
      const r = imgCrop.getBoundingClientRect();
      return {
        x: Math.max(0, Math.min(r.width, cx - r.left)),
        y: Math.max(0, Math.min(r.height, cy - r.top))
      };
    };

    stage.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      stage.setPointerCapture(e.pointerId);
      arrastrando = true;
      const p = posRel(e.clientX, e.clientY);
      startX = p.x;
      startY = p.y;
      cropRect = { x: startX, y: startY, w: 0, h: 0 };
      dibujarCaja();
    });

    stage.addEventListener("pointermove", (e) => {
      if (!arrastrando) return;
      const p = posRel(e.clientX, e.clientY);
      cropRect = {
        x: Math.min(startX, p.x),
        y: Math.min(startY, p.y),
        w: Math.abs(p.x - startX),
        h: Math.abs(p.y - startY)
      };
      dibujarCaja();
    });

    stage.addEventListener("pointerup", () => {
      arrastrando = false;
    });

    btnAplicar?.addEventListener("click", () => {
      if (!cropRect || cropRect.w < 12 || cropRect.h < 12 || !imgCrop.naturalWidth) {
        window.mostrarAviso("Arrastra el mouse encerrando la parte que quieres recortar.", "aviso");
        return;
      }
      if (!archivoRespaldoSinRecorte) {
        archivoRespaldoSinRecorte = archivoOriginal;
      }
      const scaleX = imgCrop.naturalWidth / imgCrop.clientWidth;
      const scaleY = imgCrop.naturalHeight / imgCrop.clientHeight;
      const sx = Math.max(0, Math.round(cropRect.x * scaleX));
      const sy = Math.max(0, Math.round(cropRect.y * scaleY));
      const sw = Math.max(10, Math.min(imgCrop.naturalWidth - sx, Math.round(cropRect.w * scaleX)));
      const sh = Math.max(10, Math.min(imgCrop.naturalHeight - sy, Math.round(cropRect.h * scaleY)));

      const canvas = document.createElement("canvas");
      canvas.width = sw;
      canvas.height = sh;
      canvas.getContext("2d").drawImage(imgCrop, sx, sy, sw, sh, 0, 0, sw, sh);

      canvas.toBlob((blob) => {
        if (!blob) return;
        const baseName = archivoOriginal ? archivoOriginal.name.replace(/\.[^.]+$/, "") : "foto";
        const recortadoFile = new File([blob], `${baseName}_recorte.png`, { type: "image/png" });
        cargarArchivoLocal(recortadoFile, true);
        btnDeshacer?.classList.remove("hidden");
        panel.classList.add("hidden");
        window.mostrarAviso("¡Parte recortada lista! Ahora elige abajo en el Paso 2 qué hacer.", "ok");
      }, "image/png");
    });

    btnDeshacer?.addEventListener("click", () => {
      if (archivoRespaldoSinRecorte) {
        cargarArchivoLocal(archivoRespaldoSinRecorte, false);
        window.mostrarAviso("Volviste a la foto completa original.", "ok");
      }
    });
  }

  // =========================================================================
  // EJECUCIÓN LOCAL (QUITAR FONDO / MEJORAR CALIDAD REAL-ESRGAN)
  // =========================================================================
  async function ejecutarProceso(forzarSinFondo) {
    if (!archivoOriginal) {
      window.mostrarAviso("Primero sube una foto en el Paso 1 (o pégala con Ctrl + V).", "aviso");
      document.getElementById("foto-dropzone")?.scrollIntoView({ behavior: "smooth", block: "center" });
      return null;
    }

    const radioEscala = document.querySelector('input[name="escala-foto"]:checked');
    const radioModo = document.querySelector('input[name="modo-recorte"]:checked');
    const rngTol = document.getElementById("rng-tolerancia-borde");
    const chkCalidad = document.getElementById("chk-mejorar-calidad");
    const chkTambienFondo = document.getElementById("chk-tambien-quitar-fondo");
    const selModeloUpscayl = document.getElementById("sel-modelo-upscayl");
    const modeloUpscayl = selModeloUpscayl ? selModeloUpscayl.value : "upscayl-standard-4x";

    let quitarFondo = true;
    let escala = 1;
    let mejorarCalidad = false;

    if (forzarSinFondo || accionActiva === "quitar_fondo") {
      quitarFondo = true;
      escala = 1;
      mejorarCalidad = false;
    } else {
      quitarFondo = Boolean(chkTambienFondo?.checked);
      escala = radioEscala ? parseInt(radioEscala.value, 10) : 2;
      mejorarCalidad = chkCalidad ? Boolean(chkCalidad.checked) : true;
    }

    const modoRecorte = radioModo ? radioModo.value : "ia_alta_precision";
    const tolerancia = rngTol ? parseInt(rngTol.value, 10) : 32;

    window.TallerProgreso.iniciar({
      titulo: quitarFondo ? "Quitando el fondo de tu imagen..." : `Mejorando nitidez y resolución (x${escala})...`,
      subtitulo: "Se procesa en esta computadora, sin internet.",
      segundosEstimados: escala > 1 ? 6 : 4,
      etapas: [
        { desdeSeg: 0, texto: "Analizando bordes y colores de la imagen..." },
        { desdeSeg: 2, texto: quitarFondo ? "Recortando fondo y limpiando bordes..." : "Aumentando resolución y nitidez..." },
        { desdeSeg: 5, texto: "Preparando vista previa final..." }
      ]
    });

    try {
      const fd = new FormData();
      fd.append("archivo", archivoOriginal);
      fd.append("quitar_fondo", quitarFondo ? "true" : "false");
      fd.append("mejorar_calidad", mejorarCalidad ? "true" : "false");
      fd.append("escala", String(escala));
      fd.append("modo_recorte", modoRecorte);
      fd.append("tolerancia_borde", String(tolerancia));
      fd.append("modelo_upscayl", modeloUpscayl);

      const resp = await fetch("/api/fotos/procesar", {
        method: "POST",
        body: fd
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        throw new Error(err.detail || "Error procesando la imagen");
      }
      const data = await resp.json();
      procesadaBase64 = data.imagen_base64;
      if (quitarFondo) sinFondoCacheBase64 = data.imagen_base64;

      const imgDespues = document.getElementById("img-despues");
      const infoRes = document.getElementById("foto-info-resolucion");
      if (imgDespues) imgDespues.src = procesadaBase64;
      if (infoRes) {
        const motorTxt = data.motor_usado
          ? ` · ${data.motor_usado}${data.modelo_usado ? ` (${data.modelo_usado})` : ""}`
          : "";
        infoRes.textContent =
          `Antes: ${data.ancho_original} × ${data.alto_original} px → ` +
          `Ahora: ${data.ancho_final} × ${data.alto_final} px ` +
          (data.tiene_transparencia ? "(PNG transparente sin fondo)" : "(Nitidez mejorada)") +
          motorTxt;
      }
      actualizarSlider(50);

      window.TallerProgreso.finalizarLocal({
        titulo: quitarFondo ? "¡YA TERMINÓ! Fondo eliminado con éxito" : "¡YA TERMINÓ! Nitidez y calidad mejoradas",
        subtitulo: "Mueve la barra central para ver el cambio y haz clic abajo para descargar."
      });
      return procesadaBase64;
    } catch (err) {
      window.TallerProgreso.cancelarConError(err.message || "Error al procesar la foto.");
      return null;
    }
  }

  function descargarDataUrl(dataUrl, nombreArchivo) {
    const a = document.createElement("a");
    a.href = dataUrl;
    a.download = nombreArchivo;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  }

  async function descargarCMYK() {
    if (!archivoOriginal && !procesadaBase64) {
      window.mostrarAviso("Primero sube una imagen.", "aviso");
      return;
    }
    const selFmt = document.getElementById("sel-formato-cmyk");
    const formato = selFmt ? selFmt.value : "TIFF";

    window.mostrarAviso("Generando archivo CMYK 300 DPI para imprenta...", "ok");
    try {
      const fd = new FormData();
      fd.append("formato", formato);
      if (procesadaBase64) {
        fd.append("imagen_base64", procesadaBase64);
      } else {
        fd.append("archivo", archivoOriginal);
      }

      const resp = await fetch("/api/fotos/exportar-cmyk", {
        method: "POST",
        body: fd
      });
      if (!resp.ok) throw new Error("No se pudo exportar en CMYK");

      const blob = await resp.blob();
      const ext = formato === "JPG" ? "jpg" : "tif";
      const baseName = archivoOriginal ? archivoOriginal.name.replace(/\.[^.]+$/, "") : "imagen";
      const url = URL.createObjectURL(blob);
      descargarDataUrl(url, `${baseName}_CMYK_300dpi.${ext}`);
      setTimeout(() => URL.revokeObjectURL(url), 2000);
      window.mostrarAviso(`Archivo CMYK (.${ext}) descargado listo para CorelDRAW.`, "ok");
    } catch (err) {
      window.mostrarAviso(err.message || "Error convirtiendo a CMYK.", "error");
    }
  }

  window.obtenerFotoActualParaCanva = function () {
    return {
      archivo: procesadaBase64 ? null : archivoOriginal,
      base64: procesadaBase64 || originalDataUrl,
      nombre: archivoOriginal ? archivoOriginal.name : "recorte_taller.png"
    };
  };

  window.inicializarTabFotos = function () {
    const dropzone = document.getElementById("foto-dropzone");
    const input = document.getElementById("foto-input");
    const btnCambiar = document.getElementById("btn-cambiar-foto");
    const slider = document.getElementById("slider-comparador");
    const compBox = document.getElementById("comparador-contenedor");

    if (dropzone && input) {
      dropzone.addEventListener("click", () => input.click());
      btnCambiar?.addEventListener("click", () => input.click());

      input.addEventListener("change", (e) => {
        if (e.target.files && e.target.files[0]) {
          cargarArchivoLocal(e.target.files[0], false);
        }
      });

      [dropzone, document.getElementById("barra-foto-cargada")].forEach((zone) => {
        if (!zone) return;
        zone.addEventListener("dragover", (e) => {
          e.preventDefault();
          zone.classList.add("border-blue-600");
        });
        zone.addEventListener("dragleave", () => {
          zone.classList.remove("border-blue-600");
        });
        zone.addEventListener("drop", (e) => {
          e.preventDefault();
          zone.classList.remove("border-blue-600");
          if (e.dataTransfer.files && e.dataTransfer.files[0]) {
            cargarArchivoLocal(e.dataTransfer.files[0], false);
          }
        });
      });
    }

    // Pegar imagen directamente con Ctrl + V
    window.addEventListener("paste", (e) => {
      const tabFotos = document.getElementById("tab-fotos");
      if (!tabFotos || tabFotos.classList.contains("hidden")) return;
      const items = e.clipboardData && e.clipboardData.items;
      if (!items) return;
      for (let i = 0; i < items.length; i++) {
        if (items[i].type && items[i].type.startsWith("image/")) {
          const blob = items[i].getAsFile();
          if (blob) {
            e.preventDefault();
            const pastedFile = new File([blob], `whatsapp_${Date.now()}.png`, { type: blob.type });
            cargarArchivoLocal(pastedFile, false);
            window.mostrarAviso("¡Foto pegada con Ctrl+V! Ahora elige qué hacer en el Paso 2.", "ok");
            break;
          }
        }
      }
    });

    // Tarjetas guiadas Paso 2
    document.querySelectorAll(".btn-accion-taller").forEach((btn) => {
      btn.addEventListener("click", () => seleccionarAccionTaller(btn.dataset.accionTaller));
    });

    // Consultar estado real del motor Upscayl Vulkan GPU
    fetch("/api/fotos/upscayl-estado")
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!data) return;
        const badge = document.getElementById("badge-motor-upscayl");
        if (badge) {
          if (data.disponible) {
            badge.textContent = "Upscayl Vulkan GPU Listo";
            badge.className = "px-2 py-0.5 rounded-full text-[11px] font-extrabold bg-emerald-100 text-emerald-800 border border-emerald-200";
          } else {
            badge.textContent = "Respaldo CPU ONNX";
            badge.className = "px-2 py-0.5 rounded-full text-[11px] font-extrabold bg-amber-100 text-amber-800 border border-amber-200";
          }
        }
        const sel = document.getElementById("sel-modelo-upscayl");
        if (sel && Array.isArray(data.modelos) && data.modelos.some((m) => m.instalado)) {
          sel.innerHTML = data.modelos
            .filter((m) => m.instalado)
            .map((m) => `<option value="${m.id}">${m.nombre}</option>`)
            .join("");
          if (data.modelo_default) sel.value = data.modelo_default;
        }
      })
      .catch(() => {});

    inicializarRecortadorVisual();

    document.querySelectorAll('input[name="modo-recorte"]').forEach((rad) => {
      rad.addEventListener("change", () => {
        document.querySelectorAll(".modo-recorte-card").forEach((card) => {
          const checked = card.querySelector("input")?.checked;
          card.classList.toggle("border-blue-600", Boolean(checked));
          card.classList.toggle("bg-white", Boolean(checked));
          card.classList.toggle("border-slate-200", !checked);
          card.classList.toggle("bg-white/70", !checked);
        });
      });
    });

    const rngTol = document.getElementById("rng-tolerancia-borde");
    const lblTol = document.getElementById("lbl-tolerancia-borde");
    if (rngTol && lblTol) {
      rngTol.addEventListener("input", () => {
        const v = parseInt(rngTol.value, 10);
        lblTol.textContent = v <= 24 ? "Suave" : v >= 46 ? "Fuerte" : "Normal";
      });
    }

    if (slider) {
      slider.addEventListener("input", (e) => actualizarSlider(e.target.value));
    }

    if (compBox) {
      let arrastrando = false;
      const mover = (cx) => {
        const rect = compBox.getBoundingClientRect();
        actualizarSlider(((cx - rect.left) / rect.width) * 100);
      };
      compBox.addEventListener("mousedown", (e) => {
        arrastrando = true;
        mover(e.clientX);
      });
      window.addEventListener("mouseup", () => {
        arrastrando = false;
      });
      window.addEventListener("mousemove", (e) => {
        if (arrastrando) mover(e.clientX);
      });
    }

    document.getElementById("btn-procesar-foto")?.addEventListener("click", () => ejecutarProceso(false));

    document.getElementById("btn-descargar-sin-fondo")?.addEventListener("click", async () => {
      let imgB64 = sinFondoCacheBase64;
      if (!imgB64) imgB64 = await ejecutarProceso(true);
      if (imgB64) {
        const baseName = archivoOriginal ? archivoOriginal.name.replace(/\.[^.]+$/, "") : "recorte";
        descargarDataUrl(imgB64, `${baseName}_sin_fondo.png`);
      }
    });

    document.getElementById("btn-descargar-mejorada-rgb")?.addEventListener("click", async () => {
      let imgB64 = procesadaBase64;
      if (!imgB64) imgB64 = await ejecutarProceso(false);
      if (imgB64) {
        const baseName = archivoOriginal ? archivoOriginal.name.replace(/\.[^.]+$/, "") : "mejorada";
        descargarDataUrl(imgB64, `${baseName}_mejorada_RGB.png`);
      }
    });

    document.getElementById("btn-descargar-cmyk")?.addEventListener("click", descargarCMYK);

    document.getElementById("btn-enviar-a-letrero")?.addEventListener("click", async () => {
      let imgB64 = procesadaBase64;
      if (!imgB64 && archivoOriginal) imgB64 = await ejecutarProceso(false);
      if (imgB64 || originalDataUrl) {
        window.recibirImagenDesdeFotos(imgB64 || originalDataUrl);
      }
    });

    document.getElementById("btn-enviar-como-fondo")?.addEventListener("click", () => {
      const fuente = procesadaBase64 || originalDataUrl;
      if (!fuente) {
        window.mostrarAviso("Primero sube una imagen.", "aviso");
        return;
      }
      window.recibirFondoDesdeFotos?.(fuente);
    });

    seleccionarAccionTaller("quitar_fondo");
  };
})();
