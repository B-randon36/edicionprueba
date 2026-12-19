/**
 * Pestaña 3: Cotizador Rápido de Taller (en Soles - S/)
 * - Calcula automáticamente el área en m² desde la Pestaña 1.
 * - Precios editables guardados en localStorage.
 */

(function () {
  const STORAGE_KEY = "letreros_pro_precios_materiales_v1";

  const MATERIALES_DEFAULT = [
    {
      id: "lona_13oz",
      nombre: "Lona Banner 13 oz (Impresión alta resolución)",
      tipo: "m2",
      etiquetaPrecio: "Precio por m² (S/)",
      precio: 25.0
    },
    {
      id: "vinilo_laminado",
      nombre: "Vinilo Adhesivo Laminado (Mate o Brillante)",
      tipo: "m2",
      etiquetaPrecio: "Precio por m² (S/)",
      precio: 45.0
    },
    {
      id: "luminoso_led",
      nombre: "Letrero Luminoso con estructura metálica y LED",
      tipo: "m2",
      etiquetaPrecio: "Precio por m² (S/)",
      precio: 280.0
    },
    {
      id: "placa_acrilico",
      nombre: "Placa Acrílica / Letras en Celtex (con acabado)",
      tipo: "base",
      etiquetaPrecio: "Precio base unidad (S/)",
      precio: 85.0
    }
  ];

  let materiales = [];

  function cargarPreciosGuardados() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) {
        materiales = JSON.parse(JSON.stringify(MATERIALES_DEFAULT));
        return;
      }
      const guardados = JSON.parse(raw);
      materiales = MATERIALES_DEFAULT.map((def) => {
        const match = guardados.find((g) => g.id === def.id);
        if (!match) return Object.assign({}, def);
        return Object.assign({}, def, {
          precio: !isNaN(parseFloat(match.precio)) ? parseFloat(match.precio) : def.precio
        });
      });
    } catch (e) {
      materiales = JSON.parse(JSON.stringify(MATERIALES_DEFAULT));
    }
  }

  function guardarPrecios() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(materiales));
    } catch (e) {
      // Ignorar si localStorage está restringido
    }
  }

  function calcularSubtotalMaterial(mat, areaFacturableM2, cantidad) {
    if (mat.tipo === "base") {
      const factorTamano = areaFacturableM2 > 0.5 ? 1 + (areaFacturableM2 - 0.5) * 0.8 : 1;
      return mat.precio * factorTamano * cantidad;
    }
    return mat.precio * areaFacturableM2 * cantidad;
  }

  function renderizarTablaMateriales() {
    const contenedor = document.getElementById("cot-lista-materiales");
    if (!contenedor) return;

    const anchoCm = Math.max(1, parseFloat(document.getElementById("cot-ancho")?.value) || 300);
    const altoCm = Math.max(1, parseFloat(document.getElementById("cot-alto")?.value) || 100);
    const cantidad = Math.max(1, parseInt(document.getElementById("cot-cantidad")?.value, 10) || 1);
    const extraSoles = Math.max(0, parseFloat(document.getElementById("cot-extra")?.value) || 0);
    const cobrarMinimo = Boolean(document.getElementById("chk-minimo-m2")?.checked);

    const areaRealM2 = (anchoCm / 100) * (altoCm / 100);
    const areaFacturableM2 = cobrarMinimo ? Math.max(1.0, areaRealM2) : areaRealM2;

    const lblArea = document.getElementById("cot-area-m2");
    if (lblArea) {
      lblArea.textContent = `${areaRealM2.toFixed(2)} m²` + (cobrarMinimo && areaRealM2 < 1 ? " (facturado mín. 1.00 m²)" : "");
    }

    contenedor.innerHTML = "";
    materiales.forEach((mat, idx) => {
      const subtotal = calcularSubtotalMaterial(mat, areaFacturableM2, cantidad) + extraSoles;
      const fila = document.createElement("div");
      fila.className =
        "p-4 rounded-xl border-2 border-slate-200 bg-white hover:border-blue-300 transition flex flex-col md:flex-row md:items-center justify-between gap-4";

      fila.innerHTML = `
        <div class="flex-1">
          <div class="font-bold text-slate-900 text-base">${mat.nombre}</div>
          <div class="text-xs text-slate-600 mt-0.5">
            ${mat.tipo === "m2" ? `Cálculo: S/ ${mat.precio.toFixed(2)} × ${areaFacturableM2.toFixed(2)} m² × ${cantidad} und.` : `Precio base configurable (${cantidad} und.)`}
            ${extraSoles > 0 ? ` + S/ ${extraSoles.toFixed(2)} instalación/extra` : ""}
          </div>
        </div>
        <div class="flex items-center gap-4">
          <div>
            <label class="block text-xs font-semibold text-slate-600 mb-1">${mat.etiquetaPrecio}</label>
            <div class="flex items-center">
              <span class="px-2.5 py-2 bg-slate-100 border border-r-0 border-slate-300 rounded-l-lg font-bold text-slate-700 text-sm">S/</span>
              <input type="number" step="0.5" min="1" data-idx="${idx}" value="${mat.precio}"
                class="cot-input-precio w-24 px-2.5 py-2 border border-slate-300 rounded-r-lg font-bold text-slate-900 text-base focus:outline-none focus:border-blue-600" />
            </div>
          </div>
          <div class="text-right min-w-[130px]">
            <div class="text-xs text-slate-500 font-semibold">Total Estimado</div>
            <div class="text-2xl font-extrabold text-emerald-700">S/ ${subtotal.toFixed(2)}</div>
          </div>
        </div>
      `;
      contenedor.appendChild(fila);
    });

    contenedor.querySelectorAll(".cot-input-precio").forEach((inp) => {
      inp.addEventListener("input", (e) => {
        const i = parseInt(e.target.dataset.idx, 10);
        const val = parseFloat(e.target.value);
        if (!isNaN(val) && val >= 0) {
          materiales[i].precio = val;
          guardarPrecios();
          const cardTotal = e.target.closest(".flex.items-center.gap-4").querySelector(".text-emerald-700");
          const sub = calcularSubtotalMaterial(materiales[i], areaFacturableM2, cantidad) + extraSoles;
          if (cardTotal) cardTotal.textContent = `S/ ${sub.toFixed(2)}`;
        }
      });
    });
  }

  window.sincronizarMedidasCotizador = function () {
    if (!window.TallerState) return;
    const inpAncho = document.getElementById("cot-ancho");
    const inpAlto = document.getElementById("cot-alto");
    if (inpAncho) inpAncho.value = window.TallerState.ancho_cm;
    if (inpAlto) inpAlto.value = window.TallerState.alto_cm;
    renderizarTablaMateriales();
  };

  window.inicializarTabCotizador = function () {
    cargarPreciosGuardados();

    ["cot-ancho", "cot-alto", "cot-cantidad", "cot-extra", "chk-minimo-m2"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) {
        el.addEventListener("input", renderizarTablaMateriales);
        el.addEventListener("change", renderizarTablaMateriales);
      }
    });

    const btnTraer = document.getElementById("btn-traer-medidas");
    if (btnTraer) {
      btnTraer.addEventListener("click", () => {
        window.sincronizarMedidasCotizador();
        window.mostrarAviso("Medidas actualizadas desde el Diseñador (Pestaña 1).", "ok");
      });
    }

    const btnReset = document.getElementById("btn-restaurar-precios");
    if (btnReset) {
      btnReset.addEventListener("click", () => {
        materiales = JSON.parse(JSON.stringify(MATERIALES_DEFAULT));
        guardarPrecios();
        renderizarTablaMateriales();
        window.mostrarAviso("Precios base sugeridos restaurados.", "ok");
      });
    }

    renderizarTablaMateriales();
  };
})();
