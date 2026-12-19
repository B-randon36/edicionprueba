/**
 * Controlador Principal - Asistente de Taller: Letreros Pro
 * Coordina las 4 pestañas activas:
 *   1. Estudio IA + CorelDRAW Directo (tab-corel-ia)
 *   2. Preparador de Fotos / Imprenta (tab-fotos)
 *   3. Cotizador Rápido en Soles (tab-cotizador)
 *   4. Catálogo y Estilos del Taller (tab-memoria)
 */

(function () {
  window.TallerState = {
    ancho_cm: 300,
    alto_cm: 100,
    estilos_taller: [],
  };

  window.mostrarAviso = function (mensaje, tipo = "ok") {
    const toast = document.getElementById("taller-toast");
    if (!toast) return;
    const colores = {
      ok: "bg-emerald-700 text-white border-emerald-900",
      aviso: "bg-amber-600 text-white border-amber-800",
      error: "bg-rose-700 text-white border-rose-900",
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
    const targetId = tabId === "tab-diseno" ? "tab-corel-ia" : tabId;
    ["tab-corel-ia", "tab-fotos", "tab-cotizador", "tab-memoria"].forEach((id) => {
      const sec = document.getElementById(id);
      const btn = document.querySelector(`[data-tab-target="${id}"]`);
      if (sec) sec.classList.toggle("hidden", id !== targetId);
      if (btn) btn.classList.toggle("tab-btn-active", id === targetId);
    });
    if (targetId === "tab-cotizador" && window.sincronizarMedidasCotizador) {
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
          badge.className = "flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-blue-950/60 text-sky-200 text-xs font-bold border border-sky-700/60";
          badge.innerHTML = `<span class="w-2.5 h-2.5 rounded-full bg-emerald-400 inline-block"></span><span>Estudio CorelDRAW + IAs GPU Listo</span>`;
        }
      }
    } catch (e) {
      if (badge) {
        badge.textContent = "Servidor local activo";
      }
    }
  }

  window.cargarEstilosTaller = async function () {
    try {
      const resp = await fetch("/api/estilos");
      const data = await resp.json();
      window.TallerState.estilos_taller = data.estilos || [];
      if (window.renderizarBibliotecaMemoria) {
        window.renderizarBibliotecaMemoria(window.TallerState.estilos_taller);
      }
    } catch (e) {
      // Silencioso en carga inicial
    }
  };

  // Puentes desde Pestaña 2 (Fotos) y Pestaña 4 (Catálogo de Estilos) hacia Pestaña 1 (Estudio IA + CorelDRAW)
  window.recibirImagenDesdeFotos = function (base64Png) {
    window.adjuntarImagenEnCorelIA?.(
      base64Png,
      "recorte_fotos.png",
      "Usa esta imagen recortada/procesada para armar el diseño editable en CorelDRAW: "
    );
  };

  window.recibirFondoDesdeFotos = function (fuenteImg) {
    window.adjuntarImagenEnCorelIA?.(
      fuenteImg,
      "fondo_taller.png",
      "Usa esta imagen como fondo limpio en CorelDRAW y agrega encima los elementos/textos: "
    );
  };

  window.aplicarEstiloGuardado = function (est) {
    window.insertarEstiloEnCorelIA?.(est);
  };

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-tab-target]").forEach((btn) => {
      btn.addEventListener("click", () => window.cambiarPestana(btn.dataset.tabTarget));
    });

    if (window.inicializarTabCorelIA) window.inicializarTabCorelIA();
    if (window.inicializarTabFotos) window.inicializarTabFotos();
    if (window.inicializarTabCotizador) window.inicializarTabCotizador();
    if (window.inicializarTabMemoria) window.inicializarTabMemoria();

    window.cargarEstilosTaller();
    verificarSaludOllama();
  });
})();
