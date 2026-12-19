/**
 * Catálogo local 100% vectorial de íconos para Señalética (Normativa Perú / Locales)
 * Cada ícono usa coordenadas sobre un viewBox 0 0 100 100 limpio para CorelDRAW.
 */
window.ICONOS_SENALETICA = [
  {
    id: "salida",
    nombre: "Salida / Evacuación",
    path: "M18 12 H62 V24 H30 V76 H62 V88 H18 Z M46 44 H74 V32 L92 50 L74 68 V56 H46 Z"
  },
  {
    id: "flecha_derecha",
    nombre: "Flecha Derecha",
    path: "M15 42 H62 V24 L90 50 L62 76 V58 H15 Z"
  },
  {
    id: "flecha_izquierda",
    nombre: "Flecha Izquierda",
    path: "M85 42 H38 V24 L10 50 L38 76 V58 H85 Z"
  },
  {
    id: "flecha_arriba",
    nombre: "Flecha Arriba",
    path: "M42 85 V38 H24 L50 10 L76 38 H58 V85 Z"
  },
  {
    id: "extintor",
    nombre: "Extintor",
    path: "M42 14 H58 V22 H72 V30 H56 V34 C65 36 70 43 70 52 V84 C70 88 67 90 62 90 H38 C33 90 30 88 30 84 V52 C30 43 35 36 44 34 V22 H42 Z M38 52 V66 H62 V52 Z"
  },
  {
    id: "prohibido",
    nombre: "Prohibido",
    path: "M50 10 A40 40 0 1 0 50 90 A40 40 0 1 0 50 10 Z M50 22 A28 28 0 0 1 73 66 L34 27 A28 28 0 0 1 50 22 Z M27 34 L66 73 A28 28 0 0 1 27 34 Z"
  },
  {
    id: "wifi",
    nombre: "Zona Wi-Fi",
    path: "M50 72 A7 7 0 1 0 50 86 A7 7 0 1 0 50 72 Z M28 58 C40 46 60 46 72 58 L65 65 C57 57 43 57 35 65 Z M14 43 C34 23 66 23 86 43 L79 50 C63 34 37 34 21 50 Z"
  },
  {
    id: "whatsapp",
    nombre: "WhatsApp / Pedidos",
    path: "M50 12 A36 36 0 0 0 19 66 L13 88 L36 82 A36 36 0 1 0 50 12 Z M37 33 C39 33 41 33 42 36 L46 44 C47 46 46 48 44 50 L42 52 C45 58 50 62 56 65 L59 62 C61 60 63 60 65 61 L73 65 C75 66 75 69 74 71 C72 76 66 79 60 78 C46 75 31 61 28 46 C27 40 31 34 37 33 Z"
  },
  {
    id: "banos",
    nombre: "Baños (SS.HH.)",
    path: "M30 14 A8 8 0 1 0 30 30 A8 8 0 1 0 30 14 Z M20 34 H40 V60 H35 V88 H25 V60 H20 Z M49 12 H53 V88 H49 Z M70 14 A8 8 0 1 0 70 30 A8 8 0 1 0 70 14 Z M62 34 H78 L86 64 H75 V88 H65 V64 H54 Z"
  },
  {
    id: "riesgo_electrico",
    nombre: "Riesgo Eléctrico",
    path: "M56 10 L24 54 H48 L40 90 L76 44 H52 Z"
  },
  {
    id: "ninguno",
    nombre: "Solo Texto",
    path: ""
  }
];

window.obtenerPathIcono = function (id) {
  const encontrado = window.ICONOS_SENALETICA.find((i) => i.id === id);
  return encontrado ? encontrado.path : "";
};
