/**
 * Controlador de Estudio IA Antigravity + Desglose en Canva
 * Conectado al Panel Grande de Carga en Vivo y a la Pantalla Verde de "¡YA TERMINÓ!"
 */

(function () {
  const timersActivos = new Map();
  let jobEnPrimerPlano = null; // ID del trabajo que el usuario está esperando actualmente en pantalla
  let modoSubpanelIA = "recrear_recorte"; // recrear_recorte | crear_desde_texto

  window.configurarModoSubpanelIA = function (modo) {
    modoSubpanelIA = modo;
    const selectorSubmodo = document.getElementById("selector-submodo-restaurar");
    const radioSubmodo = document.querySelector('input[name="submodo-restaurar-ia"]:checked');
    const lblInstr = document.getElementById("lbl-instruccion-ia");
    const inpInstr = document.getElementById("inp-instruccion-ia");
    const chips = document.getElementById("chips-sugerencias-ia");
    const btnEjecutar = document.getElementById("btn-ejecutar-ia-estudio");
    const chkCanva = document.getElementById("chk-ia-desglosar-canva");
    const conCanva = Boolean(chkCanva?.checked);

    if (modo === "recrear_recorte" || modo === "fondo_sin_letras") {
      selectorSubmodo?.classList.remove("hidden");
      const modoReal = radioSubmodo ? radioSubmodo.value : "recrear_recorte";
      modoSubpanelIA = modoReal;
      if (modoReal === "fondo_sin_letras") {
        chips?.classList.add("hidden");
        if (lblInstr) lblInstr.textContent = "Detalle opcional sobre el fondo que deseas conservar (puedes dejarlo vacío):";
        if (inpInstr) {
          inpInstr.placeholder = "Ej. Mantener el cielo degradado azul-naranja y las iglesias al fondo, sin ninguna letra ni balón...";
        }
        if (btnEjecutar) {
          window.setBtnIcon(btnEjecutar, "image", conCanva
            ? "Extraer Fondo sin Letras y Abrir en Canva"
            : "Generar Fondo Limpio SIN Letras", "w-6 h-6");
        }
      } else {
        chips?.classList.remove("hidden");
        if (lblInstr) lblInstr.textContent = "Indicaciones opcionales para limpiar la foto de arriba (puedes dejarlo vacío):";
        if (inpInstr) {
          inpInstr.placeholder = "Ej. Quitar los cables eléctricos y sombras, dejar el letrero plano frontal limpio (o cambiar algún texto)...";
        }
        if (btnEjecutar) {
          window.setBtnIcon(btnEjecutar, "wand", conCanva
            ? "Restaurar Foto y Desglosar en Canva"
            : "Restaurar Foto (Solo Imagen Limpia)", "w-6 h-6");
        }
      }
    } else {
      selectorSubmodo?.classList.add("hidden");
      chips?.classList.add("hidden");
      if (lblInstr) lblInstr.textContent = "Escribe qué diseño, banner, fondo o mascota quieres crear *:";
      if (inpInstr) {
        inpInstr.placeholder = "Ej. Banner comercial de Venta de Gas con balón azul, mascota naranja y número de WhatsApp grande...";
      }
      if (btnEjecutar) {
        window.setBtnIcon(btnEjecutar, "penTool", conCanva
          ? "Crear Diseño Nuevo y Desglosar en Canva"
          : "Crear Diseño Nuevo (Solo Imagen)", "w-6 h-6");
      }
    }
  };

  async function verificarEstadoPuente() {
    const badge = document.getElementById("canva-badge-puente");
    if (!badge) return;
    try {
      const resp = await fetch("/api/canva/estado-puente");
      const data = await resp.json();
      if (data.conectado) {
        badge.className = "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-extrabold bg-emerald-100 text-emerald-900 border border-emerald-300";
        badge.innerHTML = `<span class="w-2.5 h-2.5 rounded-full bg-emerald-600 inline-block"></span><span>Canva conectado</span>`;
      } else {
        badge.className = "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-extrabold bg-amber-100 text-amber-900 border border-amber-300";
        badge.innerHTML = `<span class="w-2.5 h-2.5 rounded-full bg-amber-600 inline-block"></span><span>Modo Local Offline</span>`;
      }
    } catch (e) {
      badge.textContent = "Modo local";
    }
  }

  function iniciarPollingTrabajo(jobId, mostrarEnPantallaPrincipal = false) {
    if (mostrarEnPantallaPrincipal) {
      jobEnPrimerPlano = jobId;
    }
    if (timersActivos.has(jobId)) return;

    let intentos = 0;
    const timer = setInterval(async () => {
      intentos += 1;
      try {
        const resp = await fetch(`/api/canva/trabajo/${encodeURIComponent(jobId)}`);
        if (!resp.ok) {
          clearInterval(timer);
          timersActivos.delete(jobId);
          return;
        }
        const data = await resp.json();
        const t = data.trabajo;
        if (t && (t.estado === "completado" || t.estado === "error")) {
          clearInterval(timer);
          timersActivos.delete(jobId);
          await cargarHistorialCanva();

          if (jobEnPrimerPlano === jobId && window.TallerProgreso) {
            jobEnPrimerPlano = null;
            if (t.estado === "completado") {
              window.TallerProgreso.finalizarIACanva(t);
            } else {
              window.TallerProgreso.cancelarConError(t.detalle || "No se pudo completar el proceso en IA / Canva.");
            }
          } else if (t.estado === "completado") {
            window.mostrarAviso(`¡Terminó! "${t.titulo}" ya está listo.`, "ok");
          }
        }
      } catch (e) {
        // Reintentar en siguiente ciclo
      }
      if (intentos >= 400) {
        clearInterval(timer);
        timersActivos.delete(jobId);
        if (jobEnPrimerPlano === jobId && window.TallerProgreso) {
          jobEnPrimerPlano = null;
          window.TallerProgreso.cancelarConError("El proceso tardó más de lo esperado. Revisa la lista de trabajos recientes abajo.");
        }
      }
    }, 1200);
    timersActivos.set(jobId, timer);
  }

  window.desglosarUrlEnCanvaDirecto = async function (urlImagen, tituloBase) {
    try {
      const respImg = await fetch(urlImagen);
      const blob = await respImg.blob();
      const file = new File([blob], "imagen_ia.png", { type: "image/png" });
      await enviarImagenSoloCanva(file, `${tituloBase} (Capas)`);
    } catch (e) {
      window.mostrarAviso("No se pudo enviar la imagen a Canva.", "error");
    }
  };

  async function cargarHistorialCanva() {
    const lista = document.getElementById("canva-historial-lista");
    if (!lista) return;
    try {
      const resp = await fetch("/api/canva/historial");
      const data = await resp.json();
      const items = data.disenos || [];

      lista.innerHTML = "";
      if (items.length === 0) {
        lista.innerHTML = `<div class="text-xs text-slate-500 italic">Todavía no hay trabajos guardados.</div>`;
        return;
      }

      items.forEach((item) => {
        if (item.estado === "procesando") {
          iniciarPollingTrabajo(item.job_id, false);
        }

        const card = document.createElement("div");
        card.className = "p-3.5 rounded-2xl border-2 border-slate-200 bg-slate-50/70 flex flex-col md:flex-row md:items-center justify-between gap-3";

        const thumbUrl = item.imagen_generada || item.archivo_origen || "";
        const thumbHtml = thumbUrl
          ? `<a href="${thumbUrl}" target="_blank" title="Ver imagen"><img src="${thumbUrl}" alt="${item.titulo}" class="w-16 h-16 object-contain rounded-xl border border-slate-300 checkerboard bg-white shrink-0" /></a>`
          : "";

        let botonesHtml = "";
        if (item.estado === "completado") {
          const btns = [];
          const safeTitle = (item.titulo || "diseno").replace(/[^a-zA-Z0-9_-]/g, "_");
          if (item.edit_url) {
            btns.push(`
              <a href="${item.edit_url}" target="_blank" rel="noopener noreferrer"
                class="py-2.5 px-4 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-black text-xs shadow transition inline-flex items-center gap-1.5">
                ${window.uiIcon('externalLink', 'w-4 h-4')}<span>Abrir en Canva</span>
              </a>
              <button type="button" data-copy-url="${item.edit_url}"
                class="btn-copy-canva-url py-2 px-3 rounded-xl bg-white hover:bg-slate-100 text-slate-800 font-bold text-xs border border-slate-300 inline-flex items-center gap-1.5">
                ${window.uiIcon('copy', 'w-4 h-4')}<span>Copiar Link</span>
              </button>
            `);
          }
          if (item.imagen_generada) {
            btns.push(`
              <a href="${item.imagen_generada}" download="${safeTitle}.png"
                class="py-2 px-3.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-extrabold text-xs shadow transition inline-flex items-center gap-1.5">
                ${window.uiIcon('download', 'w-4 h-4')}<span>Descargar PNG</span>
              </a>
              <button type="button" data-fondo-url="${item.imagen_generada}"
                class="btn-fondo-p1-historial py-2 px-3 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-900 font-extrabold text-xs border border-emerald-300 inline-flex items-center gap-1.5">
                ${window.uiIcon('image', 'w-4 h-4')}<span>Fondo P.1</span>
              </button>
              <button type="button" data-load-top="${item.imagen_generada}" data-load-name="${item.titulo}.png"
                class="btn-cargar-arriba py-2 px-3 rounded-xl bg-white hover:bg-blue-50 text-blue-900 font-extrabold text-xs border border-blue-200 inline-flex items-center gap-1.5">
                ${window.uiIcon('arrowUp', 'w-4 h-4')}<span>Usar arriba</span>
              </button>
            `);
            if (!item.edit_url) {
              btns.push(`
                <button type="button" data-canva-from-ia="${item.imagen_generada}" data-canva-title="${item.titulo}"
                  class="btn-desglosar-ia-posterior py-2 px-3.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-extrabold text-xs shadow transition inline-flex items-center gap-1.5">
                  ${window.uiIcon('layers', 'w-4 h-4')}<span>Desglosar en Canva</span>
                </button>
              `);
            }
          }
          botonesHtml = `<div class="flex flex-wrap items-center gap-2">${btns.join("")}</div>`;
        } else if (item.estado === "procesando") {
          botonesHtml = `
            <span class="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-blue-100 text-blue-900 text-xs font-black border border-blue-300 animate-pulse">
              ${window.uiIcon('clock', 'w-4 h-4')}<span>En proceso...</span>
            </span>
          `;
        } else {
          const safeTitle = (item.titulo || "diseno").replace(/[^a-zA-Z0-9_-]/g, "_");
          const esCuotaCanva = String(item.detalle || "").toLowerCase().includes("quota_exceeded");
          const msgEstado = esCuotaCanva
            ? "Límite gratuito de Canva Free agotado"
            : (item.detalle || item.estado);
          const extraImgBtns = item.imagen_generada
            ? `
              <a href="${item.imagen_generada}" download="${safeTitle}.png"
                class="py-2 px-3.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-extrabold text-xs shadow transition inline-flex items-center gap-1.5">
                ${window.uiIcon('download', 'w-4 h-4')}<span>Descargar PNG Limpio</span>
              </a>
              <button type="button" data-load-top="${item.imagen_generada}" data-load-name="${item.titulo}.png"
                class="btn-cargar-arriba py-2 px-3 rounded-xl bg-white hover:bg-blue-50 text-blue-900 font-extrabold text-xs border border-blue-200 inline-flex items-center gap-1.5">
                ${window.uiIcon('arrowUp', 'w-4 h-4')}<span>Usar arriba</span>
              </button>
            `
            : "";
          const urlParaReintentar = item.imagen_generada || item.archivo_origen || "";
          const btnReintentar = urlParaReintentar
            ? `
              <button type="button" data-canva-from-ia="${urlParaReintentar}" data-canva-title="${item.titulo}"
                class="btn-desglosar-ia-posterior py-2 px-3.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-extrabold text-xs shadow transition inline-flex items-center gap-1.5">
                ${window.uiIcon('layers', 'w-4 h-4')}<span>Desglosar en Canva (Sin Créditos)</span>
              </button>
            `
            : "";
          botonesHtml = `
            <div class="flex flex-wrap items-center gap-2">
              ${btnReintentar}
              ${extraImgBtns}
              <span class="px-3 py-1.5 rounded-xl bg-amber-100 text-amber-900 text-xs font-bold">
                ${msgEstado}
              </span>
            </div>
          `;
        }

        card.innerHTML = `
          <div class="flex items-center gap-3 min-w-0">
            ${thumbHtml}
            <div class="min-w-0">
              <div class="font-extrabold text-slate-900 text-sm truncate">${item.titulo}</div>
              <div class="text-xs text-slate-500 mt-0.5">${item.detalle || ""}</div>
            </div>
          </div>
          <div class="shrink-0">${botonesHtml}</div>
        `;

        card.querySelector(".btn-copy-canva-url")?.addEventListener("click", async (e) => {
          await navigator.clipboard?.writeText(e.currentTarget.dataset.copyUrl);
          window.mostrarAviso("Enlace de Canva copiado.", "ok");
        });

        card.querySelector(".btn-fondo-p1-historial")?.addEventListener("click", (e) => {
          window.recibirFondoDesdeFotos?.(e.currentTarget.dataset.fondoUrl);
        });

        card.querySelector(".btn-cargar-arriba")?.addEventListener("click", (e) => {
          window.cargarImagenDesdeUrlEnTabFotos?.(
            e.currentTarget.dataset.loadTop,
            e.currentTarget.dataset.loadName
          );
        });

        card.querySelector(".btn-desglosar-ia-posterior")?.addEventListener("click", (e) => {
          window.desglosarUrlEnCanvaDirecto(
            e.currentTarget.dataset.canvaFromIa,
            e.currentTarget.dataset.canvaTitle
          );
        });

        lista.appendChild(card);
      });
    } catch (e) {
      // Ignorar errores transitorios
    }
  }

  async function ejecutarEstudioIA() {
    const inpInstr = document.getElementById("inp-instruccion-ia");
    const selProp = document.getElementById("sel-proporcion-ia");
    const inpTitulo = document.getElementById("inp-titulo-ia-canva");
    const chkCanva = document.getElementById("chk-ia-desglosar-canva");
    const boxOrden = document.getElementById("canva-orden-manual-box");
    const txtOrden = document.getElementById("canva-orden-manual-txt");

    const fotoActual = window.obtenerFotoActualParaCanva ? window.obtenerFotoActualParaCanva() : {};
    const instruccion = (inpInstr?.value || "").trim();
    const desglosar = Boolean(chkCanva?.checked);

    if ((modoSubpanelIA === "recrear_recorte" || modoSubpanelIA === "fondo_sin_letras") && !fotoActual.archivo && !fotoActual.base64) {
      window.mostrarAviso("Primero sube tu foto arriba en el Paso 1 (o pégala con Ctrl + V).", "aviso");
      document.getElementById("foto-dropzone")?.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    if (modoSubpanelIA === "crear_desde_texto" && !instruccion) {
      window.mostrarAviso("Escribe qué diseño o imagen quieres que cree la IA.", "aviso");
      inpInstr?.focus();
      return;
    }

    const titulo = (inpTitulo?.value || "").trim() ||
      (modoSubpanelIA === "recrear_recorte"
        ? (fotoActual.nombre ? `${fotoActual.nombre.replace(/\.[^.]+$/, "")} (Limpio IA)` : "Letrero Limpio IA")
        : "Diseño Creado con IA");

    if (boxOrden) boxOrden.classList.add("hidden");

    // Mostrar inmediatamente el Panel Grande de Carga en Vivo
    window.TallerProgreso?.iniciar({
      titulo: desglosar
        ? "Generando imagen limpia y desglosando capas en Canva..."
        : "Generando tu imagen limpia en alta calidad...",
      subtitulo: "Modo rápido activo. Te avisaremos apenas esté terminado.",
      segundosEstimados: desglosar ? 34 : 22,
      etapas: desglosar
        ? [
            { desdeSeg: 0, texto: "Paso 1 de 3: Enviando foto e indicaciones..." },
            { desdeSeg: 4, texto: "Paso 2 de 3: Generando imagen nítida en alta resolución..." },
            { desdeSeg: 20, texto: "Paso 3 de 3: Separando letras, objetos y fondo en Canva..." }
          ]
        : [
            { desdeSeg: 0, texto: "Paso 1 de 2: Enviando solicitud..." },
            { desdeSeg: 4, texto: "Paso 2 de 2: Generando imagen limpia en alta calidad..." }
          ]
    });

    try {
      const fd = new FormData();
      fd.append("modo_ia", modoSubpanelIA);
      fd.append("instruccion", instruccion);
      fd.append("proporcion", selProp?.value || "16:9 Horizontal");
      fd.append("titulo", titulo);
      fd.append("desglosar_canva", desglosar ? "true" : "false");

      if (modoSubpanelIA === "recrear_recorte" || modoSubpanelIA === "fondo_sin_letras") {
        if (fotoActual.archivo) {
          fd.append("archivo", fotoActual.archivo);
        } else if (fotoActual.base64) {
          fd.append("imagen_base64", fotoActual.base64);
        }
      }

      const resp = await fetch("/api/canva/generar-ia", {
        method: "POST",
        body: fd
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        throw new Error(err.detail || "No se pudo iniciar la generación IA.");
      }
      const data = await resp.json();
      await cargarHistorialCanva();

      if (data.modo === "automatico_antigravity" && data.trabajo?.job_id) {
        iniciarPollingTrabajo(data.trabajo.job_id, true);
      } else {
        window.TallerProgreso?.cancelarConError("El servidor no está conectado en vivo a Antigravity.");
        if (boxOrden && txtOrden && data.orden_manual) {
          txtOrden.value = data.orden_manual;
          boxOrden.classList.remove("hidden");
        }
      }
    } catch (err) {
      window.TallerProgreso?.cancelarConError(err.message || "Error al iniciar generación IA.");
    }
  }

  async function enviarImagenSoloCanva(archivoDirecto, tituloForzado) {
    const inpTitulo = document.getElementById("inp-titulo-canva");
    const boxOrden = document.getElementById("canva-orden-manual-box");
    const txtOrden = document.getElementById("canva-orden-manual-txt");

    const fotoActual = window.obtenerFotoActualParaCanva ? window.obtenerFotoActualParaCanva() : {};
    const archivoUsar = archivoDirecto || fotoActual.archivo;
    const base64Usar = !archivoUsar ? fotoActual.base64 : "";

    if (!archivoUsar && !base64Usar) {
      window.mostrarAviso("Primero sube una foto arriba en el Paso 1 (o arrástrala al recuadro de Canva).", "aviso");
      document.getElementById("foto-dropzone")?.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }

    const titulo = tituloForzado || (inpTitulo?.value || "").trim() ||
      (archivoUsar ? archivoUsar.name.replace(/\.[^.]+$/, "") : (fotoActual.nombre ? fotoActual.nombre.replace(/\.[^.]+$/, "") : "Diseño Taller Canva"));

    if (boxOrden) boxOrden.classList.add("hidden");

    window.TallerProgreso?.iniciar({
      titulo: "Subiendo tu imagen y desglosando capas editables en Canva...",
      subtitulo: "Conserva el 100% de colores originales. Toma unos 18 a 30 segundos.",
      segundosEstimados: 22,
      etapas: [
        { desdeSeg: 0, texto: "Paso 1 de 2: Optimizando imagen y subiendo a tu cuenta de Canva..." },
        { desdeSeg: 7, texto: "Paso 2 de 2: Separando letras, objetos y fondo en capas editables..." }
      ]
    });

    try {
      const fd = new FormData();
      fd.append("titulo", titulo);
      if (archivoUsar) {
        fd.append("archivo", archivoUsar);
      } else {
        fd.append("imagen_base64", base64Usar);
      }

      const resp = await fetch("/api/canva/desglosar", {
        method: "POST",
        body: fd
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        throw new Error(err.detail || "No se pudo enviar la imagen a Canva.");
      }
      const data = await resp.json();
      await cargarHistorialCanva();

      if (data.modo === "automatico_antigravity" && data.trabajo?.job_id) {
        iniciarPollingTrabajo(data.trabajo.job_id, true);
      } else {
        window.TallerProgreso?.cancelarConError("El servidor no está conectado en vivo a Antigravity.");
        if (boxOrden && txtOrden && data.orden_manual) {
          txtOrden.value = data.orden_manual;
          boxOrden.classList.remove("hidden");
        }
      }
    } catch (err) {
      window.TallerProgreso?.cancelarConError(err.message || "Error conectando con Canva.");
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    verificarEstadoPuente();
    cargarHistorialCanva();

    document.querySelectorAll('input[name="submodo-restaurar-ia"]').forEach((rad) => {
      rad.addEventListener("change", () => {
        document.querySelectorAll(".card-submodo-ia").forEach((c) => {
          const act = c.querySelector("input")?.checked;
          c.classList.toggle("border-indigo-600", Boolean(act));
          c.classList.toggle("bg-white", Boolean(act));
          c.classList.toggle("border-slate-200", !act);
          c.classList.toggle("bg-white/70", !act);
        });
        const chkCanva = document.getElementById("chk-ia-desglosar-canva");
        if (chkCanva && rad.value === "fondo_sin_letras") {
          chkCanva.checked = false;
        }
        window.configurarModoSubpanelIA(rad.value);
      });
    });

    document.getElementById("chk-ia-desglosar-canva")?.addEventListener("change", () => {
      window.configurarModoSubpanelIA(modoSubpanelIA);
    });

    document.querySelectorAll(".chip-ia").forEach((chip) => {
      chip.addEventListener("click", () => {
        const area = document.getElementById("inp-instruccion-ia");
        if (area) {
          area.value = chip.dataset.chip;
          area.focus();
        }
      });
    });

    function enviarImagenADesgloseCorel(archivoDirecto) {
      const titulo = (document.getElementById("inp-titulo-canva")?.value || "").trim();
      const fotoActual = window.obtenerFotoActualParaCanva ? window.obtenerFotoActualParaCanva() : null;
      const fuente = archivoDirecto || fotoActual?.archivo || fotoActual?.base64;
      const nombre = archivoDirecto?.name || fotoActual?.nombre || "imagen_desglose.png";
      if (!fuente) {
        window.mostrarAviso("Primero sube una imagen en el Paso 1 o arrástrala en el cuadro inferior.", "aviso");
        return;
      }
      const notaTitulo = titulo ? ` (Trabajo: ${titulo})` : "";
      const promptCorel =
        `Desglosa esta imagen por completo en capas editables dentro de CorelDRAW${notaTitulo}: ` +
        "separa el fondo limpio, recorta cada gráfico/objeto con transparencia y convierte todos los textos a texto artístico editable.";
      window.adjuntarImagenEnCorelIA?.(fuente, nombre, promptCorel);
    }

    document.getElementById("btn-ejecutar-ia-estudio")?.addEventListener("click", ejecutarEstudioIA);
    document.getElementById("btn-desglosar-canva")?.addEventListener("click", () => enviarImagenADesgloseCorel(null));

    const canvaDrop = document.getElementById("canva-dropzone");
    const inpDirecto = document.getElementById("inp-canva-archivo-directo");
    if (canvaDrop && inpDirecto) {
      canvaDrop.addEventListener("click", () => inpDirecto.click());
      canvaDrop.addEventListener("dragover", (e) => {
        e.preventDefault();
        canvaDrop.classList.add("border-teal-600", "bg-teal-100/60");
      });
      canvaDrop.addEventListener("dragleave", () => {
        canvaDrop.classList.remove("border-teal-600", "bg-teal-100/60");
      });
      canvaDrop.addEventListener("drop", (e) => {
        e.preventDefault();
        canvaDrop.classList.remove("border-teal-600", "bg-teal-100/60");
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
          enviarImagenADesgloseCorel(e.dataTransfer.files[0]);
        }
      });
    }
    if (inpDirecto) {
      inpDirecto.addEventListener("change", (e) => {
        if (e.target.files && e.target.files[0]) {
          enviarImagenADesgloseCorel(e.target.files[0]);
          inpDirecto.value = "";
        }
      });
    }

    document.getElementById("btn-copiar-orden-canva")?.addEventListener("click", async () => {
      const txt = document.getElementById("canva-orden-manual-txt")?.value || "";
      await navigator.clipboard?.writeText(txt);
      window.mostrarAviso("Orden copiada.", "ok");
    });

    document.getElementById("btn-refrescar-canva")?.addEventListener("click", cargarHistorialCanva);
  });
})();
