/**
 * Controlador Principal - Asistente de Taller: Letreros Pro
 * Coordina las 4 pestañas, la barra de estilos guardados en SQLite,
 * los 5 apartados especializados de la Pestaña 1, las 4 variaciones SVG en vivo
 * y la generación de Prompts Maestros con Qwen (qwen2.5:7b) + guardado en pedidos/.
 */

(function () {
  const PRESETS_APARTADOS = {
    fachadas: {
      medidas: [
        { label: "300 × 100 cm", w: 300, h: 100 },
        { label: "200 × 80 cm", w: 200, h: 80 },
        { label: "80 × 200 cm", w: 80, h: 200 },
        { label: "400 × 120 cm", w: 400, h: 120 }
      ],
      defaultTexto: {
        titulo: "FERRETERÍA EL SOL",
        subtitulo: "MATERIALES DE CONSTRUCCIÓN Y HERRAMIENTAS",
        contacto: "Jr. San Román 450 - Juliaca | Cel. 951 234 567"
      }
    },
    bandera: {
      medidas: [
        { label: "60 × 60 cm", w: 60, h: 60 },
        { label: "50 × 80 cm", w: 50, h: 80 },
        { label: "80 × 50 cm", w: 80, h: 50 }
      ],
      defaultTexto: {
        titulo: "BOTICA SALUD",
        subtitulo: "ATENCIÓN 24 HORAS",
        contacto: "A 20 METROS →"
      }
    },
    placas: {
      medidas: [
        { label: "40 × 30 cm", w: 40, h: 30 },
        { label: "60 × 40 cm", w: 60, h: 40 },
        { label: "30 × 20 cm", w: 30, h: 20 }
      ],
      defaultTexto: {
        titulo: "ESTUDIO JURÍDICO QUISPE",
        subtitulo: "ABOGADOS & NOTARÍA · DERECHO CIVIL Y PENAL",
        contacto: "Oficina 204 · Atención Lun-Sáb | Cel. 951 000 111"
      }
    },
    senaletica: {
      medidas: [
        { label: "30 × 20 cm", w: 30, h: 20 },
        { label: "20 × 30 cm", w: 20, h: 30 },
        { label: "40 × 60 cm", w: 40, h: 60 },
        { label: "30 × 30 cm", w: 30, h: 30 }
      ],
      defaultTexto: {
        titulo: "SALIDA DE EMERGENCIA",
        subtitulo: "ZONA SEGURA DE EVACUACIÓN",
        contacto: ""
      }
    },
    logotipos: {
      medidas: [
        { label: "50 × 50 cm", w: 50, h: 50 },
        { label: "100 × 100 cm", w: 100, h: 100 },
        { label: "80 × 50 cm", w: 80, h: 50 }
      ],
      defaultTexto: {
        titulo: "CONSTRUCTORA ANDINA",
        subtitulo: "INGENIERÍA Y ARQUITECTURA",
        contacto: "JULIACA · PERÚ"
      }
    }
  };

  const VARIACIONES_LISTA = [
    { id: "centrado", titulo: "1. Clásico Centrado", subtitulo: "Equilibrio limpio y máxima lectura a distancia" },
    { id: "izquierda", titulo: "2. Bloque Lateral Moderno", subtitulo: "Barra vertical moderna de alto impacto" },
    { id: "banda", titulo: "3. Franja Inferior Comercial", subtitulo: "Destaca dirección o teléfono en franja sólida" },
    { id: "marco", titulo: "4. Marco Minimalista", subtitulo: "Encuadre elegante listo para corte o placas" },
    { id: "impacto_comercial", titulo: "5. Impacto Comercial Peruano", subtitulo: "Silueta gruesa, pastilla adaptable y barra WhatsApp" },
    { id: "promocion_foto", titulo: "6. Promoción / Campaña con Foto", subtitulo: "Producto o foto protagonista + franja fuerte" }
  ];

  window.TallerState = {
    apartado: "fachadas",
    ancho_cm: 300,
    alto_cm: 100,
    escala: "1:1",
    margen_cm: 5,
    lado_soporte: "izquierda",
    doble_cara: false,
    marco: "simple",
    guia_perforaciones: true,
    icono_senaletica: "salida",
    iniciales: "CA",
    contenedor_logo: "circulo",
    titulo: "FERRETERÍA EL SOL",
    subtitulo: "MATERIALES DE CONSTRUCCIÓN Y HERRAMIENTAS",
    contacto: "Jr. San Román 450 - Juliaca | Cel. 951 234 567",
    sello_izquierdo: "",
    sello_derecho: "",
    forma_texto: "recto",
    curvatura_texto: 0.34,
    borde_texto: "ninguno",
    color_borde_texto: "#000000",
    contenedor_titulo: "ninguno",
    barra_whatsapp: false,
    color_fondo: "#111111",
    color_texto: "#FFFFFF",
    color_acento: "#D4AF37",
    tipografia: "Montserrat",
    fondo_imagen_base64: "",
    opacidad_velo_fondo: 25,
    logo_base64: "",
    logo_posicion: "izquierda",
    logo_tamano: 1.0,
    variacion_destacada: "centrado",
    prompt_nano_banana: "",
    prompt_antigravity: "",
    estilos_taller: [],
    ver_todos_estilos: false,
    texto_modificado_manualmente: false
  };

  window.mostrarAviso = function (mensaje, tipo = "ok") {
    const toast = document.getElementById("taller-toast");
    if (!toast) return;
    const colores = {
      ok: "bg-emerald-700 text-white border-emerald-900",
      aviso: "bg-amber-600 text-white border-amber-800",
      error: "bg-rose-700 text-white border-rose-900"
    };
    toast.className = `fixed bottom-5 right-5 z-50 px-5 py-3.5 rounded-xl shadow-2xl border-2 font-bold text-sm transition-all duration-200 ${colores[tipo] || colores.ok}`;
    toast.textContent = mensaje;
    toast.classList.remove("hidden");
    clearTimeout(window._toastTimer);
    window._toastTimer = setTimeout(() => {
      toast.classList.add("hidden");
    }, 3800);
  };

  window.cambiarPestana = function (tabId) {
    ["tab-diseno", "tab-fotos", "tab-cotizador", "tab-memoria"].forEach((id) => {
      const sec = document.getElementById(id);
      const btn = document.querySelector(`[data-tab-target="${id}"]`);
      if (sec) sec.classList.toggle("hidden", id !== tabId);
      if (btn) btn.classList.toggle("tab-btn-active", id === tabId);
    });
    if (tabId === "tab-cotizador" && window.sincronizarMedidasCotizador) {
      window.sincronizarMedidasCotizador();
    }
  };

  async function verificarSaludOllama() {
    const badge = document.getElementById("badge-ollama-status");
    try {
      const resp = await fetch("/api/salud");
      const data = await resp.json();
      const ol = data.ollama || {};
      if (badge) {
        if (ol.online && ol.modelo_texto_activo) {
          const vTxt = ol.vision_disponible ? ` + Visión (${ol.modelo_vision_activo})` : "";
          badge.className = "flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-emerald-100 text-emerald-900 text-xs font-bold border border-emerald-300";
          badge.innerHTML = `<span class="w-2.5 h-2.5 rounded-full bg-emerald-600 inline-block"></span><span>IA Local Activa: ${ol.modelo_texto_activo}${vTxt}</span>`;
        } else {
          badge.className = "flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-amber-100 text-amber-900 text-xs font-bold border border-amber-300";
          badge.innerHTML = `<span class="w-2.5 h-2.5 rounded-full bg-amber-600 inline-block"></span><span>Modo Offline Seguro (Sin Ollama)</span>`;
        }
      }
    } catch (e) {
      if (badge) {
        badge.textContent = "Servidor local activo";
      }
    }
  }

  function renderizarBarraEstilosTaller() {
    const fila = document.getElementById("barra-estilos-guardados");
    if (!fila) return;
    const S = window.TallerState;
    const filtrados = S.ver_todos_estilos
      ? S.estilos_taller
      : S.estilos_taller.filter((e) => e.apartado === S.apartado);

    fila.innerHTML = "";
    if (filtrados.length === 0) {
      fila.innerHTML = `<span class="text-xs text-slate-500 italic py-1">No hay estilos guardados en este apartado aún. Puedes guardar uno nuevo en la Pestaña 4.</span>`;
      return;
    }

    filtrados.forEach((est) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className =
        "flex items-center gap-2.5 px-3.5 py-2 rounded-xl border-2 border-slate-200 bg-white hover:border-blue-600 hover:bg-blue-50 transition shadow-sm text-left shrink-0";
      btn.innerHTML = `
        <div class="flex -space-x-1">
          <span class="w-5 h-5 rounded-full border border-slate-300 inline-block" style="background:${est.color_fondo}"></span>
          <span class="w-5 h-5 rounded-full border border-slate-300 inline-block" style="background:${est.color_texto}"></span>
          <span class="w-5 h-5 rounded-full border border-slate-300 inline-block" style="background:${est.color_acento}"></span>
        </div>
        <div>
          <div class="text-xs font-extrabold text-slate-900 leading-tight">${est.nombre}</div>
          <div class="text-[11px] text-slate-500">${est.tipografia} · Marco ${est.marco}</div>
        </div>
      `;
      btn.addEventListener("click", () => window.aplicarEstiloGuardado(est, false));
      fila.appendChild(btn);
    });
  }

  window.cargarEstilosTaller = async function () {
    try {
      const resp = await fetch("/api/estilos");
      const data = await resp.json();
      window.TallerState.estilos_taller = data.estilos || [];
      renderizarBarraEstilosTaller();
      if (window.renderizarBibliotecaMemoria) {
        window.renderizarBibliotecaMemoria(window.TallerState.estilos_taller);
      }
    } catch (e) {
      // Silencioso en caso de carga inicial
    }
  };

  window.aplicarEstiloGuardado = function (est, cambiarApartado = false) {
    const S = window.TallerState;
    if (cambiarApartado && est.apartado) {
      seleccionarApartado(est.apartado, false);
    }
    S.color_fondo = est.color_fondo || S.color_fondo;
    S.color_texto = est.color_texto || S.color_texto;
    S.color_acento = est.color_acento || S.color_acento;
    S.tipografia = est.tipografia || S.tipografia;
    S.marco = est.marco || S.marco;
    S.variacion_destacada = est.variacion_preferida || S.variacion_destacada;

    sincronizarInputsDesdeEstado();
    renderizarVariacionesSVG();
    window.mostrarAviso(`Estilo aplicado: "${est.nombre}"`, "ok");
  };

  function sincronizarInputsDesdeEstado() {
    const S = window.TallerState;
    const setVal = (id, v) => {
      const el = document.getElementById(id);
      if (el) el.value = v;
    };
    setVal("inp-ancho-cm", S.ancho_cm);
    setVal("inp-alto-cm", S.alto_cm);
    setVal("sel-escala", S.escala);
    setVal("inp-margen-cm", S.margen_cm);
    setVal("sel-lado-soporte", S.lado_soporte);
    setVal("sel-marco-placa", S.marco);
    setVal("inp-iniciales", S.iniciales);
    setVal("sel-contenedor-logo", S.contenedor_logo);
    setVal("inp-titulo", S.titulo);
    setVal("inp-subtitulo", S.subtitulo);
    setVal("inp-contacto", S.contacto);
    setVal("inp-color-fondo", S.color_fondo);
    setVal("inp-color-texto", S.color_texto);
    setVal("inp-color-acento", S.color_acento);
    setVal("lbl-hex-fondo", S.color_fondo.toUpperCase());
    setVal("lbl-hex-texto", S.color_texto.toUpperCase());
    setVal("lbl-hex-acento", S.color_acento.toUpperCase());
    setVal("sel-tipografia", S.tipografia);
    setVal("sel-logo-pos", S.logo_posicion);

    const chkDoble = document.getElementById("chk-doble-cara");
    if (chkDoble) chkDoble.checked = S.doble_cara;
    const chkPerf = document.getElementById("chk-perforaciones");
    if (chkPerf) chkPerf.checked = S.guia_perforaciones;

    const lblHexF = document.getElementById("txt-hex-fondo");
    const lblHexT = document.getElementById("txt-hex-texto");
    const lblHexA = document.getElementById("txt-hex-acento");
    if (lblHexF) lblHexF.textContent = S.color_fondo.toUpperCase();
    if (lblHexT) lblHexT.textContent = S.color_texto.toUpperCase();
    if (lblHexA) lblHexA.textContent = S.color_acento.toUpperCase();
  }

  function renderizarPresetsMedidas() {
    const box = document.getElementById("box-presets-medidas");
    if (!box) return;
    const S = window.TallerState;
    const conf = PRESETS_APARTADOS[S.apartado] || PRESETS_APARTADOS.fachadas;
    box.innerHTML = "";

    conf.medidas.forEach((m) => {
      const activo = Number(S.ancho_cm) === m.w && Number(S.alto_cm) === m.h;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className =
        "px-3 py-1.5 rounded-lg text-xs font-extrabold border transition " +
        (activo
          ? "bg-blue-700 text-white border-blue-800"
          : "bg-slate-100 text-slate-800 border-slate-300 hover:bg-blue-50");
      btn.textContent = m.label;
      btn.addEventListener("click", () => {
        S.ancho_cm = m.w;
        S.alto_cm = m.h;
        if (S.apartado === "fachadas" && Math.max(m.w, m.h) > 300) {
          S.escala = "1:10";
        }
        sincronizarInputsDesdeEstado();
        renderizarPresetsMedidas();
        renderizarVariacionesSVG();
      });
      box.appendChild(btn);
    });
  }

  function renderizarGaleriaIconosSenaletica() {
    const grid = document.getElementById("galeria-iconos-senaletica");
    if (!grid) return;
    const S = window.TallerState;
    grid.innerHTML = "";

    (window.ICONOS_SENALETICA || []).forEach((ico) => {
      const activo = S.icono_senaletica === ico.id;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className =
        "p-2 rounded-xl border-2 flex flex-col items-center justify-center gap-1 transition text-center " +
        (activo ? "border-blue-700 bg-blue-50 text-blue-900" : "border-slate-200 bg-white hover:border-blue-400 text-slate-700");
      btn.innerHTML = ico.path
        ? `<svg viewBox="0 0 100 100" class="w-8 h-8"><path d="${ico.path}" fill="currentColor"/></svg><span class="text-[11px] font-bold leading-tight">${ico.nombre}</span>`
        : `<span class="w-8 h-8 flex items-center justify-center font-black text-sm">ABC</span><span class="text-[11px] font-bold leading-tight">${ico.nombre}</span>`;
      btn.addEventListener("click", () => {
        S.icono_senaletica = ico.id;
        renderizarGaleriaIconosSenaletica();
        renderizarVariacionesSVG();
      });
      grid.appendChild(btn);
    });
  }

  function seleccionarApartado(apartado, aplicarDefaults = true) {
    const S = window.TallerState;
    S.apartado = apartado;

    document.querySelectorAll(".apartado-card").forEach((el) => {
      el.classList.toggle("apartado-card-active", el.dataset.apartado === apartado);
    });

    // Mostrar controles específicos de cada apartado
    ["fachadas", "bandera", "placas", "senaletica", "logotipos"].forEach((ap) => {
      const panel = document.getElementById(`controles-especificos-${ap}`);
      if (panel) panel.classList.toggle("hidden", ap !== apartado);
    });

    if (aplicarDefaults) {
      const conf = PRESETS_APARTADOS[apartado];
      if (conf && conf.medidas[0]) {
        S.ancho_cm = conf.medidas[0].w;
        S.alto_cm = conf.medidas[0].h;
        S.escala = "1:1";
      }
      if (apartado === "placas") {
        S.margen_cm = 3;
        S.marco = "doble";
      } else if (apartado === "senaletica") {
        S.margen_cm = 2;
        S.color_fondo = "#008F39";
        S.color_texto = "#FFFFFF";
        S.color_acento = "#FFFFFF";
      } else {
        S.margen_cm = 5;
      }
      if (!S.texto_modificado_manualmente && conf?.defaultTexto) {
        S.titulo = conf.defaultTexto.titulo;
        S.subtitulo = conf.defaultTexto.subtitulo;
        S.contacto = conf.defaultTexto.contacto;
      }
    }

    sincronizarInputsDesdeEstado();
    renderizarPresetsMedidas();
    renderizarBarraEstilosTaller();
    if (apartado === "senaletica") renderizarGaleriaIconosSenaletica();
    renderizarVariacionesSVG();
  }

  function obtenerNombreLimpioArchivo(variacionId, ext) {
    const S = window.TallerState;
    const base = (S.titulo || "letrero")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[^a-z0-9]+/g, "_")
      .replace(/^_|_$/g, "")
      .slice(0, 28) || "letrero";
    return `${base}_${S.ancho_cm}x${S.alto_cm}cm_${variacionId}.${ext}`;
  }

  function renderizarVariacionesSVG() {
    const grid = document.getElementById("grid-variaciones-svg");
    if (!grid) return;
    const S = window.TallerState;

    // Etiqueta resumen de medidas físicas para CorelDRAW
    const factor = S.escala === "1:10" ? 0.1 : 1;
    const wFinal = S.apartado === "bandera" && S.doble_cara ? (S.ancho_cm * 2 + 10) * factor : S.ancho_cm * factor;
    const hFinal = S.alto_cm * factor;
    const lblMedidas = document.getElementById("resumen-medida-corel");
    if (lblMedidas) {
      lblMedidas.textContent =
        `Salida SVG física: ${Math.round(wFinal * 100) / 100}cm × ${Math.round(hFinal * 100) / 100}cm ` +
        `(Escala ${S.escala}` +
        (S.apartado === "bandera" && S.doble_cara ? " · Doble Cara A+B" : "") +
        `)`;
    }

    grid.innerHTML = "";
    VARIACIONES_LISTA.forEach((v) => {
      const paramsVar = Object.assign({}, S, { variacion: v.id, incluir_guias: true });
      const svgXml = window.generarSVGCorel(paramsVar);
      const esDestacada = S.variacion_destacada === v.id;

      const card = document.createElement("div");
      card.className =
        "bg-white rounded-2xl border-2 shadow-sm overflow-hidden flex flex-col justify-between transition " +
        (esDestacada ? "border-blue-600 ring-2 ring-blue-100" : "border-slate-200");

      card.innerHTML = `
        <div>
          <div class="px-4 py-2.5 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
            <div>
              <h3 class="font-extrabold text-slate-900 text-sm">${v.titulo}</h3>
              <p class="text-[11px] text-slate-500">${v.subtitulo}</p>
            </div>
            ${esDestacada ? `<span class="text-[11px] font-bold px-2 py-0.5 rounded-full bg-blue-100 text-blue-800">Sugerida</span>` : ""}
          </div>
          <div class="svg-preview-box">${svgXml}</div>
        </div>
        <div class="p-3 bg-white border-t border-slate-100 grid grid-cols-3 gap-1.5">
          <button type="button" class="btn-dl-svg py-2.5 px-2 rounded-xl bg-blue-700 hover:bg-blue-800 text-white font-extrabold text-[11px] flex items-center justify-center gap-1 shadow-sm transition">
            ${window.uiIcon('download', 'w-3.5 h-3.5')}<span>SVG Corel</span>
          </button>
          <button type="button" class="btn-dl-pdf py-2.5 px-2 rounded-xl bg-rose-700 hover:bg-rose-800 text-white font-extrabold text-[11px] flex items-center justify-center gap-1 shadow-sm transition">
            ${window.uiIcon('fileText', 'w-3.5 h-3.5')}<span>PDF Corel</span>
          </button>
          <button type="button" class="btn-dl-png py-2.5 px-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-extrabold text-[11px] flex items-center justify-center gap-1 shadow-sm transition">
            ${window.uiIcon('image', 'w-3.5 h-3.5')}<span>PNG Muestra</span>
          </button>
        </div>
      `;

      card.querySelector(".btn-dl-svg").addEventListener("click", () => {
        S.variacion_destacada = v.id;
        const fname = obtenerNombreLimpioArchivo(v.id, "svg");
        window.descargarArchivoSVG(svgXml, fname);
        window.mostrarAviso(`SVG "${fname}" listo para arrastrar a CorelDRAW.`, "ok");
      });

      card.querySelector(".btn-dl-pdf").addEventListener("click", async () => {
        S.variacion_destacada = v.id;
        const fname = obtenerNombreLimpioArchivo(v.id, "pdf");
        window.mostrarAviso(`Generando PDF vectorial "${fname}"...`, "ok");
        await window.descargarArchivoPDFCorel(svgXml, fname);
      });

      card.querySelector(".btn-dl-png").addEventListener("click", () => {
        S.variacion_destacada = v.id;
        const fname = obtenerNombreLimpioArchivo(v.id, "png");
        window.descargarMuestraPNGWhatsApp(paramsVar, fname);
        window.mostrarAviso(`Muestra limpia PNG descargada.`, "ok");
      });

      grid.appendChild(card);
    });
  }

  window.recibirImagenDesdeFotos = function (base64Png) {
    const S = window.TallerState;
    S.logo_base64 = base64Png;
    actualizarVistaLogoCargado();
    window.cambiarPestana("tab-diseno");
    renderizarVariacionesSVG();
    window.mostrarAviso("Producto / Logo integrado en las 6 propuestas del letrero.", "ok");
  };

  window.recibirFondoDesdeFotos = async function (fuenteImg) {
    const S = window.TallerState;
    let dataUrl = fuenteImg || "";
    if (dataUrl && !dataUrl.startsWith("data:")) {
      try {
        const resp = await fetch(dataUrl);
        const blob = await resp.blob();
        dataUrl = await new Promise((resolve) => {
          const r = new FileReader();
          r.onload = (e) => resolve(e.target.result);
          r.readAsDataURL(blob);
        });
      } catch (e) {
        window.mostrarAviso("No se pudo cargar la imagen de fondo.", "error");
        return;
      }
    }
    S.fondo_imagen_base64 = dataUrl;
    actualizarVistaFondoCargado();
    window.cambiarPestana("tab-diseno");
    renderizarVariacionesSVG();
    window.mostrarAviso("Fondo escénico limpio aplicado en las 6 propuestas.", "ok");
  };

  function actualizarVistaFondoCargado() {
    const S = window.TallerState;
    const box = document.getElementById("box-fondo-img-actual");
    const thumb = document.getElementById("img-fondo-thumb");
    if (!box || !thumb) return;
    if (S.fondo_imagen_base64) {
      thumb.src = S.fondo_imagen_base64;
      box.classList.remove("hidden");
    } else {
      thumb.src = "";
      box.classList.add("hidden");
    }
  }

  function actualizarVistaLogoCargado() {
    const S = window.TallerState;
    const box = document.getElementById("box-logo-actual");
    const thumb = document.getElementById("img-logo-thumb");
    if (!box || !thumb) return;
    if (S.logo_base64) {
      thumb.src = S.logo_base64;
      box.classList.remove("hidden");
    } else {
      thumb.src = "";
      box.classList.add("hidden");
    }
  }

  async function generarPromptMaestroUI() {
    const S = window.TallerState;
    const btn = document.getElementById("btn-generar-prompt-maestro");
    const panel = document.getElementById("panel-resultado-prompts");
    const txtNano = document.getElementById("txt-prompt-nano");
    const txtAnti = document.getElementById("txt-prompt-antigravity");
    const avisoBox = document.getElementById("aviso-origen-prompt");

    if (btn) {
      btn.disabled = true;
      window.setBtnIcon(btn, "clock", "Redactando ficha y prompt...");
    }

    try {
      const payload = {
        apartado: S.apartado,
        variacion: S.variacion_destacada,
        ancho_cm: S.ancho_cm,
        alto_cm: S.alto_cm,
        escala: S.escala,
        margen_cm: S.margen_cm,
        titulo: S.titulo,
        subtitulo: S.subtitulo,
        contacto: S.contacto,
        color_fondo: S.color_fondo,
        color_texto: S.color_texto,
        color_acento: S.color_acento,
        tipografia: S.tipografia
      };

      const resp = await fetch("/api/prompts/generar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      const data = await resp.json();

      S.prompt_nano_banana = data.prompt_nano_banana || "";
      S.prompt_antigravity = data.prompt_antigravity || "";

      if (txtNano) txtNano.value = S.prompt_nano_banana;
      if (txtAnti) txtAnti.value = S.prompt_antigravity;
      if (avisoBox) {
        avisoBox.textContent = data.modelo_usado
          ? `Generado en el equipo local (${data.modelo_usado})`
          : `${data.aviso || "Generado con plantilla local"}`;
      }
      if (panel) panel.classList.remove("hidden");
      window.mostrarAviso("Prompts Maestros listos para copiar o guardar.", "ok");
    } catch (err) {
      window.mostrarAviso("No se pudo conectar al servidor local.", "error");
    } finally {
      if (btn) {
        btn.disabled = false;
        window.setBtnIcon(btn, "fileText", "Generar Ficha y Prompt Maestro");
      }
    }
  }

  async function guardarEnCarpetaPedidosUI() {
    const S = window.TallerState;
    const pNano = document.getElementById("txt-prompt-nano")?.value || S.prompt_nano_banana;
    const pAnti = document.getElementById("txt-prompt-antigravity")?.value || S.prompt_antigravity;
    const cliente = document.getElementById("inp-cliente-pedido")?.value || "Cliente de Taller";

    try {
      const resp = await fetch("/api/pedidos/guardar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          cliente,
          apartado: S.apartado,
          ancho_cm: S.ancho_cm,
          alto_cm: S.alto_cm,
          escala: S.escala,
          titulo: S.titulo,
          subtitulo: S.subtitulo,
          contacto: S.contacto,
          color_fondo: S.color_fondo,
          color_texto: S.color_texto,
          color_acento: S.color_acento,
          tipografia: S.tipografia,
          prompt_nano_banana: pNano,
          prompt_antigravity: pAnti
        })
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) throw new Error("Error al guardar el archivo");
      const lbl = document.getElementById("lbl-guardado-pedido");
      if (lbl) {
        lbl.textContent = `Guardado en ${data.ruta_relativa} (${data.fecha})`;
        lbl.classList.remove("hidden");
      }
      window.mostrarAviso("Guardado con éxito en pedidos/pedido_actual.md", "ok");
    } catch (err) {
      window.mostrarAviso(err.message || "No se pudo guardar el pedido.", "error");
    }
  }

  function inicializarEventosPestana1() {
    const S = window.TallerState;

    // Navegación principal de pestañas
    document.querySelectorAll("[data-tab-target]").forEach((btn) => {
      btn.addEventListener("click", () => window.cambiarPestana(btn.dataset.tabTarget));
    });

    // Selector de los 5 apartados
    document.querySelectorAll(".apartado-card").forEach((card) => {
      card.addEventListener("click", () => seleccionarApartado(card.dataset.apartado, true));
    });

    // Filtro barra estilos guardados
    document.getElementById("chk-ver-todos-estilos")?.addEventListener("change", (e) => {
      S.ver_todos_estilos = e.target.checked;
      renderizarBarraEstilosTaller();
    });

    // Inputs numéricos y selectores de dimensión / escala
    const bindInput = (id, fn) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.addEventListener("input", fn);
      el.addEventListener("change", fn);
    };

    bindInput("inp-ancho-cm", (e) => {
      S.ancho_cm = Math.max(5, parseFloat(e.target.value) || 50);
      renderizarPresetsMedidas();
      renderizarVariacionesSVG();
    });
    bindInput("inp-alto-cm", (e) => {
      S.alto_cm = Math.max(5, parseFloat(e.target.value) || 50);
      renderizarPresetsMedidas();
      renderizarVariacionesSVG();
    });
    bindInput("sel-escala", (e) => {
      S.escala = e.target.value;
      renderizarVariacionesSVG();
    });
    bindInput("inp-margen-cm", (e) => {
      S.margen_cm = Math.max(0.5, parseFloat(e.target.value) || 2);
      renderizarVariacionesSVG();
    });

    // Controles específicos Bandera, Placas, Logotipos
    bindInput("sel-lado-soporte", (e) => {
      S.lado_soporte = e.target.value;
      renderizarVariacionesSVG();
    });
    bindInput("chk-doble-cara", (e) => {
      S.doble_cara = e.target.checked;
      renderizarVariacionesSVG();
    });
    bindInput("sel-marco-placa", (e) => {
      S.marco = e.target.value;
      renderizarVariacionesSVG();
    });
    bindInput("chk-perforaciones", (e) => {
      S.guia_perforaciones = e.target.checked;
      renderizarVariacionesSVG();
    });
    bindInput("inp-iniciales", (e) => {
      S.iniciales = e.target.value;
      renderizarVariacionesSVG();
    });
    bindInput("sel-contenedor-logo", (e) => {
      S.contenedor_logo = e.target.value;
      renderizarVariacionesSVG();
    });

    // Botones colores normativos Señalética Perú
    document.querySelectorAll(".btn-color-normativo").forEach((btn) => {
      btn.addEventListener("click", () => {
        S.color_fondo = btn.dataset.bg;
        S.color_texto = btn.dataset.fg;
        S.color_acento = btn.dataset.ac;
        sincronizarInputsDesdeEstado();
        renderizarVariacionesSVG();
      });
    });

    // Textos comunes
    bindInput("inp-titulo", (e) => {
      S.titulo = e.target.value;
      S.texto_modificado_manualmente = true;
      renderizarVariacionesSVG();
    });
    bindInput("inp-subtitulo", (e) => {
      S.subtitulo = e.target.value;
      S.texto_modificado_manualmente = true;
      renderizarVariacionesSVG();
    });
    bindInput("inp-contacto", (e) => {
      S.contacto = e.target.value;
      S.texto_modificado_manualmente = true;
      renderizarVariacionesSVG();
    });

    document.getElementById("btn-mayusculas")?.addEventListener("click", () => {
      S.titulo = (S.titulo || "").toUpperCase();
      S.subtitulo = (S.subtitulo || "").toUpperCase();
      sincronizarInputsDesdeEstado();
      renderizarVariacionesSVG();
    });

    // Logo PNG opcional
    document.getElementById("inp-logo-file")?.addEventListener("change", (e) => {
      const f = e.target.files && e.target.files[0];
      if (!f) return;
      const reader = new FileReader();
      reader.onload = (ev) => {
        S.logo_base64 = ev.target.result;
        actualizarVistaLogoCargado();
        renderizarVariacionesSVG();
      };
      reader.readAsDataURL(f);
    });
    document.getElementById("btn-quitar-logo")?.addEventListener("click", () => {
      S.logo_base64 = "";
      const inp = document.getElementById("inp-logo-file");
      if (inp) inp.value = "";
      actualizarVistaLogoCargado();
      renderizarVariacionesSVG();
    });
    bindInput("sel-logo-pos", (e) => {
      S.logo_posicion = e.target.value;
      renderizarVariacionesSVG();
    });
    bindInput("sel-logo-tamano", (e) => {
      S.logo_tamano = parseFloat(e.target.value) || 1.0;
      renderizarVariacionesSVG();
    });

    // Fondo escénico limpio sin letras
    document.getElementById("inp-fondo-img-file")?.addEventListener("change", (e) => {
      const f = e.target.files && e.target.files[0];
      if (!f) return;
      const reader = new FileReader();
      reader.onload = (ev) => {
        S.fondo_imagen_base64 = ev.target.result;
        actualizarVistaFondoCargado();
        renderizarVariacionesSVG();
      };
      reader.readAsDataURL(f);
    });
    document.getElementById("btn-quitar-fondo-img")?.addEventListener("click", () => {
      S.fondo_imagen_base64 = "";
      const inp = document.getElementById("inp-fondo-img-file");
      if (inp) inp.value = "";
      actualizarVistaFondoCargado();
      renderizarVariacionesSVG();
    });
    bindInput("rng-velo-fondo", (e) => {
      S.opacidad_velo_fondo = parseInt(e.target.value, 10) || 0;
      const lbl = document.getElementById("lbl-velo-fondo");
      if (lbl) lbl.textContent = `${S.opacidad_velo_fondo}%`;
      renderizarVariacionesSVG();
    });

    // Trayectoria del Título (Recto / Arco / Sonrisa / Onda / Inclinado)
    document.querySelectorAll(".btn-forma-texto").forEach((btn) => {
      btn.addEventListener("click", () => {
        S.forma_texto = btn.dataset.formaTexto || "recto";
        document.querySelectorAll(".btn-forma-texto").forEach((b) => {
          const act = b.dataset.formaTexto === S.forma_texto;
          b.classList.toggle("border-blue-700", act);
          b.classList.toggle("bg-blue-50", act);
          b.classList.toggle("text-blue-950", act);
          b.classList.toggle("border-slate-200", !act);
          b.classList.toggle("bg-white", !act);
          b.classList.toggle("text-slate-700", !act);
        });
        document.getElementById("box-curvatura-texto")?.classList.toggle("hidden", S.forma_texto === "recto");
        renderizarVariacionesSVG();
      });
    });

    bindInput("rng-curvatura-texto", (e) => {
      S.curvatura_texto = (parseInt(e.target.value, 10) || 34) / 100;
      renderizarVariacionesSVG();
    });

    // Silueta exterior, cápsulas adaptables, barra WhatsApp y sellos laterales
    bindInput("sel-borde-texto", (e) => {
      S.borde_texto = e.target.value;
      renderizarVariacionesSVG();
    });
    bindInput("inp-color-borde-texto", (e) => {
      S.color_borde_texto = e.target.value;
      renderizarVariacionesSVG();
    });
    bindInput("sel-contenedor-titulo", (e) => {
      S.contenedor_titulo = e.target.value;
      renderizarVariacionesSVG();
    });
    bindInput("chk-barra-whatsapp", (e) => {
      S.barra_whatsapp = e.target.checked;
      renderizarVariacionesSVG();
    });
    bindInput("inp-sello-izq", (e) => {
      S.sello_izquierdo = e.target.value;
      renderizarVariacionesSVG();
    });
    bindInput("inp-sello-der", (e) => {
      S.sello_derecho = e.target.value;
      renderizarVariacionesSVG();
    });

    // Paletas predefinidas y selectores libres de color
    document.querySelectorAll(".btn-paleta-preset").forEach((btn) => {
      btn.addEventListener("click", () => {
        S.color_fondo = btn.dataset.bg;
        S.color_texto = btn.dataset.fg;
        S.color_acento = btn.dataset.ac;
        sincronizarInputsDesdeEstado();
        renderizarVariacionesSVG();
      });
    });

    bindInput("inp-color-fondo", (e) => {
      S.color_fondo = e.target.value;
      sincronizarInputsDesdeEstado();
      renderizarVariacionesSVG();
    });
    bindInput("inp-color-texto", (e) => {
      S.color_texto = e.target.value;
      sincronizarInputsDesdeEstado();
      renderizarVariacionesSVG();
    });
    bindInput("inp-color-acento", (e) => {
      S.color_acento = e.target.value;
      sincronizarInputsDesdeEstado();
      renderizarVariacionesSVG();
    });

    document.getElementById("btn-invertir-colores")?.addEventListener("click", () => {
      const tmp = S.color_fondo;
      S.color_fondo = S.color_texto;
      S.color_texto = tmp;
      sincronizarInputsDesdeEstado();
      renderizarVariacionesSVG();
    });

    // Tipografía
    bindInput("sel-tipografia", (e) => {
      S.tipografia = e.target.value;
      renderizarVariacionesSVG();
    });

    // Prompt Maestro + Guardado en pedidos/pedido_actual.md
    document.getElementById("btn-generar-prompt-maestro")?.addEventListener("click", generarPromptMaestroUI);
    document.getElementById("btn-guardar-pedido")?.addEventListener("click", guardarEnCarpetaPedidosUI);

    document.getElementById("btn-copiar-prompts")?.addEventListener("click", async () => {
      const p1 = document.getElementById("txt-prompt-nano")?.value || "";
      const p2 = document.getElementById("txt-prompt-antigravity")?.value || "";
      const combinado = `=== PROMPT PARA NANO BANANA 3 ===\n${p1}\n\n=== PROMPT TÉCNICO PARA ANTIGRAVITY ===\n${p2}`;
      await navigator.clipboard?.writeText(combinado);
      window.mostrarAviso("Ambos Prompts Maestros copiados al portapapeles.", "ok");
    });

    document.getElementById("btn-copiar-nano")?.addEventListener("click", async () => {
      const p1 = document.getElementById("txt-prompt-nano")?.value || "";
      await navigator.clipboard?.writeText(p1);
      window.mostrarAviso("Prompt para Nano Banana 3 copiado.", "ok");
    });

    document.getElementById("btn-copiar-anti")?.addEventListener("click", async () => {
      const p2 = document.getElementById("txt-prompt-antigravity")?.value || "";
      await navigator.clipboard?.writeText(p2);
      window.mostrarAviso("Prompt técnico para Antigravity copiado.", "ok");
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    inicializarEventosPestana1();
    if (window.inicializarTabFotos) window.inicializarTabFotos();
    if (window.inicializarTabCotizador) window.inicializarTabCotizador();
    if (window.inicializarTabMemoria) window.inicializarTabMemoria();

    seleccionarApartado("fachadas", false);
    sincronizarInputsDesdeEstado();
    renderizarPresetsMedidas();
    renderizarVariacionesSVG();
    window.cargarEstilosTaller();
    verificarSaludOllama();
  });
})();
