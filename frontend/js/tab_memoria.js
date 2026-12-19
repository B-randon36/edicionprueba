/**
 * Pestaña 4: Analizador de Diseños y Memoria del Taller
 * - Sube foto de trabajo anterior a referencias/
 * - Extrae colores HEX dominantes y proporción automáticamente en Python
 * - Analiza con visión local (qwen2.5vl:7b / respaldo qwen2.5vl:3b) o etiquetas + qwen2.5:7b
 * - Guarda en taller_estilos.db y actualiza inmediatamente la Pestaña 1
 */

(function () {
  let archivoReferenciaRuta = "";
  let coloresDetectados = [];
  let proporcionDetectada = "";
  let etiquetasSeleccionadas = new Set();

  function renderizarSwatches(colores) {
    const box = document.getElementById("mem-swatches");
    if (!box) return;
    box.innerHTML = "";
    (colores || []).forEach((hex) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "flex items-center gap-2 px-3 py-1.5 rounded-lg border border-slate-300 bg-white shadow-sm text-xs font-bold hover:border-blue-600";
      chip.title = "Haz clic para copiar código HEX";
      chip.innerHTML = `<span class="w-5 h-5 rounded border border-slate-300 inline-block" style="background:${hex}"></span><span>${hex}</span>`;
      chip.addEventListener("click", () => {
        navigator.clipboard?.writeText(hex);
        window.mostrarAviso(`Color ${hex} copiado.`, "ok");
      });
      box.appendChild(chip);
    });
  }

  function poblarFormularioSugerencia(adn, sug) {
    if (adn) {
      if (adn.color_fondo) document.getElementById("mem-color-fondo").value = adn.color_fondo;
      if (adn.color_texto) document.getElementById("mem-color-texto").value = adn.color_texto;
      if (adn.color_acento) document.getElementById("mem-color-acento").value = adn.color_acento;
      const lblProp = document.getElementById("mem-proporcion");
      if (lblProp) lblProp.textContent = adn.proporcion || "-";
    }
    if (sug) {
      if (sug.nombre_sugerido) document.getElementById("mem-nombre").value = sug.nombre_sugerido;
      if (sug.apartado) document.getElementById("mem-apartado").value = sug.apartado;
      if (sug.tipografia) document.getElementById("mem-tipografia").value = sug.tipografia;
      if (sug.marco) document.getElementById("mem-marco").value = sug.marco;
      if (sug.variacion_preferida) document.getElementById("mem-variacion").value = sug.variacion_preferida;
      if (sug.notas) document.getElementById("mem-notas").value = sug.notas;

      const badge = document.getElementById("mem-badge-metodo");
      if (badge) {
        if (sug.metodo === "vision_ia") {
          badge.className = "inline-block px-3 py-1 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800";
          badge.textContent = `Analizado automáticamente (${sug.modelo_usado})`;
        } else if (sug.metodo === "texto_ia") {
          badge.className = "inline-block px-3 py-1 rounded-full text-xs font-bold bg-blue-100 text-blue-800";
          badge.textContent = `Ficha ajustada (${sug.modelo_usado})`;
        } else {
          badge.className = "inline-block px-3 py-1 rounded-full text-xs font-bold bg-amber-100 text-amber-800";
          badge.textContent = "Extracción local de colores";
        }
      }
    }
  }

  async function subirYAnalizarReferencia(file) {
    if (!file) return;
    const estado = document.getElementById("mem-estado-carga");
    const previewImg = document.getElementById("mem-img-preview");
    const panelFicha = document.getElementById("mem-panel-ficha");

    const reader = new FileReader();
    reader.onload = (e) => {
      if (previewImg) {
        previewImg.src = e.target.result;
        previewImg.classList.remove("hidden");
      }
    };
    reader.readAsDataURL(file);

    if (estado) estado.textContent = "Extrayendo colores y proporción de la foto...";

    try {
      const fd = new FormData();
      fd.append("archivo", file);
      fd.append("etiquetas_manuales", Array.from(etiquetasSeleccionadas).join(", "));
      fd.append("descripcion_manual", document.getElementById("mem-descripcion-manual")?.value || "");

      const resp = await fetch("/api/memoria/analizar", {
        method: "POST",
        body: fd
      });
      if (!resp.ok) throw new Error("No se pudo analizar la foto de referencia.");
      const data = await resp.json();

      archivoReferenciaRuta = data.archivo_referencia || "";
      coloresDetectados = data.adn?.colores_dominantes || [];
      proporcionDetectada = data.adn?.proporcion_corta || "";

      renderizarSwatches(coloresDetectados);
      poblarFormularioSugerencia(data.adn, data.sugerencia_ia);
      if (panelFicha) panelFicha.classList.remove("hidden");
      if (estado) estado.textContent = `Foto guardada en referencias/${data.nombre_archivo}`;
      window.mostrarAviso("ADN de diseño extraído correctamente.", "ok");
    } catch (err) {
      if (estado) estado.textContent = "No se pudo analizar la imagen.";
      window.mostrarAviso(err.message || "Error analizando referencia.", "error");
    }
  }

  async function reestructurarConTextoIA() {
    const btn = document.getElementById("btn-reestructurar-ia");
    if (btn) {
      btn.disabled = true;
      window.setBtnIcon(btn, "clock", "Ajustando ficha...", "w-4 h-4");
    }
    try {
      const payload = {
        archivo_referencia: archivoReferenciaRuta,
        colores_dominantes: coloresDetectados.length ? coloresDetectados : [
          document.getElementById("mem-color-fondo").value,
          document.getElementById("mem-color-texto").value,
          document.getElementById("mem-color-acento").value
        ],
        proporcion: proporcionDetectada || "3:1",
        etiquetas_manuales: Array.from(etiquetasSeleccionadas),
        descripcion_manual: document.getElementById("mem-descripcion-manual")?.value || ""
      };
      const resp = await fetch("/api/memoria/estructurar-texto", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      if (!resp.ok) throw new Error("No se pudo estructurar con IA");
      const data = await resp.json();
      poblarFormularioSugerencia(null, data.sugerencia_ia);
      document.getElementById("mem-panel-ficha")?.classList.remove("hidden");
      window.mostrarAviso("Ficha actualizada con las etiquetas indicadas.", "ok");
    } catch (err) {
      window.mostrarAviso(err.message || "Error al estructurar ficha.", "error");
    } finally {
      if (btn) {
        btn.disabled = false;
        window.setBtnIcon(btn, "sliders", "Ajustar Ficha según Etiquetas", "w-4 h-4");
      }
    }
  }

  async function guardarEstiloEnBiblioteca() {
    const nombre = (document.getElementById("mem-nombre")?.value || "").trim();
    if (!nombre) {
      window.mostrarAviso("Escribe un nombre fácil para recordar este estilo.", "aviso");
      document.getElementById("mem-nombre")?.focus();
      return;
    }

    const payload = {
      nombre,
      apartado: document.getElementById("mem-apartado").value,
      color_fondo: document.getElementById("mem-color-fondo").value,
      color_texto: document.getElementById("mem-color-texto").value,
      color_acento: document.getElementById("mem-color-acento").value,
      tipografia: document.getElementById("mem-tipografia").value,
      marco: document.getElementById("mem-marco").value,
      variacion_preferida: document.getElementById("mem-variacion").value,
      proporcion: proporcionDetectada,
      notas: document.getElementById("mem-notas").value,
      imagen_referencia: archivoReferenciaRuta
    };

    try {
      const resp = await fetch("/api/estilos", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      if (!resp.ok) throw new Error("No se pudo guardar el estilo.");
      await window.cargarEstilosTaller();
      window.mostrarAviso(`Estilo "${nombre}" guardado. ¡Ya aparece en la Pestaña 1!`, "ok");
    } catch (err) {
      window.mostrarAviso(err.message || "Error guardando en SQLite.", "error");
    }
  }

  window.renderizarBibliotecaMemoria = function (estilos) {
    const grid = document.getElementById("mem-lista-estilos");
    if (!grid) return;
    grid.innerHTML = "";

    const nombresApartado = {
      fachadas: "Fachadas / Gigantografías",
      bandera: "Esquinado / Bandera",
      placas: "Placas / Acrílico",
      senaletica: "Señalética",
      logotipos: "Logotipos"
    };

    estilos.forEach((est) => {
      const card = document.createElement("div");
      card.className = "bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-col justify-between gap-3";
      card.innerHTML = `
        <div>
          <div class="flex items-center justify-between gap-2 mb-2">
            <span class="text-xs font-bold px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700">
              ${nombresApartado[est.apartado] || est.apartado}
            </span>
            <span class="text-xs text-slate-500 font-semibold">${est.tipografia}</span>
          </div>
          <h4 class="font-extrabold text-slate-900 text-base">${est.nombre}</h4>
          ${est.notas ? `<p class="text-xs text-slate-600 mt-1">${est.notas}</p>` : ""}
          <div class="flex items-center gap-2 mt-3">
            <span class="w-7 h-7 rounded-md border border-slate-300" title="Fondo ${est.color_fondo}" style="background:${est.color_fondo}"></span>
            <span class="w-7 h-7 rounded-md border border-slate-300" title="Texto ${est.color_texto}" style="background:${est.color_texto}"></span>
            <span class="w-7 h-7 rounded-md border border-slate-300" title="Acento ${est.color_acento}" style="background:${est.color_acento}"></span>
            <span class="text-xs text-slate-500 ml-1">Marco: ${est.marco}</span>
          </div>
        </div>
        <div class="flex items-center gap-2 pt-2 border-t border-slate-100">
          <button type="button" class="btn-usar-mem flex-1 py-2 px-3 bg-blue-700 hover:bg-blue-800 text-white text-xs font-bold rounded-lg transition">
            Usar en Pestaña 1
          </button>
          <button type="button" class="btn-del-mem py-2 px-3 bg-rose-50 hover:bg-rose-100 text-rose-700 text-xs font-bold rounded-lg transition">
            Eliminar
          </button>
        </div>
      `;

      card.querySelector(".btn-usar-mem").addEventListener("click", () => {
        window.aplicarEstiloGuardado(est, true);
        window.cambiarPestana("tab-diseno");
      });

      card.querySelector(".btn-del-mem").addEventListener("click", async () => {
        const resp = await fetch(`/api/estilos/${est.id}`, { method: "DELETE" });
        if (resp.ok) {
          await window.cargarEstilosTaller();
          window.mostrarAviso("Estilo eliminado de la biblioteca.", "ok");
        }
      });

      grid.appendChild(card);
    });
  };

  window.inicializarTabMemoria = function () {
    const dropzone = document.getElementById("mem-dropzone");
    const input = document.getElementById("mem-input");

    if (dropzone && input) {
      dropzone.addEventListener("click", () => input.click());
      input.addEventListener("change", (e) => {
        if (e.target.files && e.target.files[0]) {
          subirYAnalizarReferencia(e.target.files[0]);
        }
      });
      dropzone.addEventListener("dragover", (e) => {
        e.preventDefault();
        dropzone.classList.add("border-blue-600", "bg-blue-50");
      });
      dropzone.addEventListener("dragleave", () => {
        dropzone.classList.remove("border-blue-600", "bg-blue-50");
      });
      dropzone.addEventListener("drop", (e) => {
        e.preventDefault();
        dropzone.classList.remove("border-blue-600", "bg-blue-50");
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
          subirYAnalizarReferencia(e.dataTransfer.files[0]);
        }
      });
    }

    document.querySelectorAll(".mem-tag-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const tag = btn.dataset.tag;
        if (etiquetasSeleccionadas.has(tag)) {
          etiquetasSeleccionadas.delete(tag);
          btn.classList.remove("bg-blue-700", "text-white", "border-blue-700");
          btn.classList.add("bg-white", "text-slate-700", "border-slate-300");
        } else {
          etiquetasSeleccionadas.add(tag);
          btn.classList.remove("bg-white", "text-slate-700", "border-slate-300");
          btn.classList.add("bg-blue-700", "text-white", "border-blue-700");
        }
      });
    });

    document.getElementById("btn-reestructurar-ia")?.addEventListener("click", reestructurarConTextoIA);
    document.getElementById("btn-guardar-estilo")?.addEventListener("click", guardarEstiloEnBiblioteca);
  };
})();
