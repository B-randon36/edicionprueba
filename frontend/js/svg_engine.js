/**
 * Motor Vectorial Universal SVG / PDF 100% compatible con CorelDRAW.
 * Soporta todo tipo de diseño de taller:
 * - Textos Rectos, Arco Superior, Arco Inferior, Onda Suave, Inclinado Dinámico y Sello Circular.
 * - Filete / Silueta exterior gruesa + Sombra sólida 3D en capa independiente (<g id="Silueta_Texto">).
 * - Cápsulas y cintas vectoriales que se adaptan automáticamente al ancho del texto.
 * - Barra comercial de WhatsApp con ícono vectorial sobresaliendo + 2 sellos promocionales opcionales.
 * - Imagen de Fondo Escénico limpio (sin letras) con velo de contraste regulable (<g id="Fondo_Imagen">).
 * - 6 Variaciones en vivo (4 minimalistas + Impacto Comercial Peruano + Promoción / Campaña con Foto).
 */

(function () {
  function escXml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function charWeight(ch) {
    if ("Iil1|.,:;'!¡".includes(ch)) return 0.46;
    if ("MWmw@%".includes(ch)) return 1.30;
    if (ch === " ") return 0.50;
    if ("rftjJ()[]-".includes(ch)) return 0.68;
    return 0.98;
  }

  function estimateTextWidth(text, fontSize) {
    const clean = String(text || "");
    if (!clean) return 0;
    let total = 0;
    for (let i = 0; i < clean.length; i++) {
      total += charWeight(clean[i]) * fontSize * 0.60;
    }
    return total;
  }

  function fitFontSize(text, maxWidth, desiredSize, minSize = 16) {
    const clean = String(text || "").trim();
    if (!clean) return desiredSize;
    const estW = estimateTextWidth(clean, desiredSize);
    if (estW <= maxWidth || estW <= 0) return Number(desiredSize.toFixed(1));
    const scaled = desiredSize * (maxWidth / estW);
    return Number(Math.max(minSize, scaled).toFixed(1));
  }

  function fmtCm(val) {
    const rounded = Math.round(val * 100) / 100;
    return `${rounded}cm`;
  }

  /**
   * Construye el texto principal en línea recta o curva (arco arriba, arco abajo, onda, inclinado),
   * devolviendo { fillEls, silhouetteEls, guideEls, bbox } listos para capas separadas en CorelDRAW.
   */
  function buildStyledText({
    rawText,
    cx,
    baselineY,
    anchor = "middle",
    fontFamily,
    fontSize,
    fillColor,
    forma = "recto",
    curvatura = 0.34,
    estiloBorde = "ninguno",
    colorBorde = "#000000"
  }) {
    const clean = String(rawText || "").trim();
    const res = { fillEls: [], silhouetteEls: [], guideEls: [], width: 0 };
    if (!clean) return res;

    const fontEsc = escXml(fontFamily);
    const totalW = estimateTextWidth(clean, fontSize);
    res.width = totalW;

    let strokeW = 0;
    let conSombra3D = false;
    if (estiloBorde === "fino") {
      strokeW = Math.max(4, fontSize * 0.10);
    } else if (estiloBorde === "grueso") {
      strokeW = Math.max(8, fontSize * 0.22);
    } else if (estiloBorde === "sombra3d") {
      strokeW = Math.max(8, fontSize * 0.22);
      conSombra3D = true;
    }

    const dxShadow = strokeW * 0.55;
    const dyShadow = strokeW * 0.65;

    function pushSingleTag(xPos, yPos, extraTransform, textContent, anchorMode) {
      const tAttr = extraTransform ? ` transform="${extraTransform}"` : "";
      const txtEsc = escXml(textContent);

      if (strokeW > 0) {
        if (conSombra3D) {
          const shTr = extraTransform
            ? `translate(${dxShadow.toFixed(1)},${dyShadow.toFixed(1)}) ${extraTransform}`
            : `translate(${dxShadow.toFixed(1)},${dyShadow.toFixed(1)})`;
          res.silhouetteEls.push(
            `<text x="${xPos.toFixed(1)}" y="${yPos.toFixed(1)}" transform="${shTr}" fill="${colorBorde}" stroke="${colorBorde}" stroke-width="${strokeW.toFixed(1)}" stroke-linejoin="round" stroke-linecap="round" font-family="${fontEsc}" font-size="${fontSize.toFixed(1)}" font-weight="bold" text-anchor="${anchorMode}">${txtEsc}</text>`
          );
        }
        res.silhouetteEls.push(
          `<text x="${xPos.toFixed(1)}" y="${yPos.toFixed(1)}"${tAttr} fill="none" stroke="${colorBorde}" stroke-width="${strokeW.toFixed(1)}" stroke-linejoin="round" stroke-linecap="round" font-family="${fontEsc}" font-size="${fontSize.toFixed(1)}" font-weight="bold" text-anchor="${anchorMode}">${txtEsc}</text>`
        );
      }

      res.fillEls.push(
        `<text x="${xPos.toFixed(1)}" y="${yPos.toFixed(1)}"${tAttr} fill="${fillColor}" font-family="${fontEsc}" font-size="${fontSize.toFixed(1)}" font-weight="bold" text-anchor="${anchorMode}">${txtEsc}</text>`
      );
    }

    // 1. Texto recto o inclinado: un solo nodo <text> limpio
    if (forma === "recto" || clean.length < 2) {
      pushSingleTag(cx, baselineY, "", clean, anchor);
      return res;
    }

    if (forma === "inclinado") {
      const deg = -(5 + curvatura * 14);
      const pivotX = anchor === "start" ? cx + totalW / 2 : cx;
      pushSingleTag(cx, baselineY, `rotate(${deg.toFixed(1)} ${pivotX.toFixed(1)} ${(baselineY - fontSize * 0.3).toFixed(1)})`, clean, anchor);
      return res;
    }

    // Para trayectorias curvas usamos el centro real del bloque
    const centerX = anchor === "start" ? cx + totalW / 2 : cx;
    const chars = Array.from(clean);
    const charAdvances = chars.map((c) => charWeight(c) * fontSize * 0.62);
    const arcSpan = charAdvances.reduce((a, b) => a + b, 0);

    // 2. Arco Superior (⌒) o Arco Inferior (⌣)
    if (forma === "arco_arriba" || forma === "arco_abajo") {
      const factorLen = Math.min(1.15, Math.max(0.45, arcSpan / (fontSize * 4.5)));
      const sweepDeg = Math.min(148, Math.max(22, curvatura * 145 * factorLen));
      const sweepRad = (sweepDeg * Math.PI) / 180;
      const radius = Math.max(fontSize * 1.4, arcSpan / sweepRad);
      const sagitta = radius * (1 - Math.cos(sweepRad / 2));

      const esArriba = forma === "arco_arriba";
      const circleCy = esArriba
        ? baselineY + radius - sagitta * 0.42
        : baselineY - radius - fontSize * 0.25 + sagitta * 0.42;

      let cursor = -arcSpan / 2;
      chars.forEach((ch, i) => {
        const adv = charAdvances[i];
        const s = cursor + adv / 2;
        cursor += adv;
        if (ch === " ") return;

        const alpha = s / radius;
        const px = centerX + radius * Math.sin(alpha);
        const py = esArriba
          ? circleCy - radius * Math.cos(alpha)
          : circleCy + radius * Math.cos(alpha);
        const rotDeg = esArriba
          ? (alpha * 180) / Math.PI
          : -(alpha * 180) / Math.PI;

        pushSingleTag(0, 0, `translate(${px.toFixed(1)},${py.toFixed(1)}) rotate(${rotDeg.toFixed(2)})`, ch, "middle");
      });

      // Incluir el arco vectorial exacto en Guia_Margen_Eliminar por si desean adaptar nuevo texto en CorelDRAW
      const a0 = -sweepRad / 2;
      const a1 = sweepRad / 2;
      const gx0 = centerX + radius * Math.sin(a0);
      const gy0 = esArriba ? circleCy - radius * Math.cos(a0) : circleCy + radius * Math.cos(a0);
      const gx1 = centerX + radius * Math.sin(a1);
      const gy1 = esArriba ? circleCy - radius * Math.cos(a1) : circleCy + radius * Math.cos(a1);
      const sweepFlag = esArriba ? 1 : 0;
      res.guideEls.push(
        `<path id="Trayecto_Curva_Texto" d="M ${gx0.toFixed(1)} ${gy0.toFixed(1)} A ${radius.toFixed(1)} ${radius.toFixed(1)} 0 0 ${sweepFlag} ${gx1.toFixed(1)} ${gy1.toFixed(1)}" fill="none" stroke="#00FFFF" stroke-width="1.8" stroke-dasharray="10,8" />`
      );
      return res;
    }

    // 3. Onda Suave / Banderola (∼)
    if (forma === "onda") {
      const amp = fontSize * (0.16 + curvatura * 0.42);
      const halfSpan = Math.max(1, arcSpan / 2);
      let cursor = -halfSpan;

      chars.forEach((ch, i) => {
        const adv = charAdvances[i];
        const s = cursor + adv / 2;
        cursor += adv;
        if (ch === " ") return;

        const u = s / halfSpan; // [-1, 1]
        const px = centerX + s;
        const py = baselineY - amp * Math.sin(Math.PI * u);
        const slope = (-amp * Math.PI * Math.cos(Math.PI * u)) / halfSpan;
        const rotDeg = (Math.atan(slope) * 180) / Math.PI;

        pushSingleTag(0, 0, `translate(${px.toFixed(1)},${py.toFixed(1)}) rotate(${rotDeg.toFixed(2)})`, ch, "middle");
      });

      res.guideEls.push(
        `<path id="Trayecto_Onda_Texto" d="M ${(centerX - halfSpan).toFixed(1)} ${baselineY.toFixed(1)} Q ${(centerX - halfSpan / 2).toFixed(1)} ${(baselineY + amp * 1.4).toFixed(1)} ${centerX.toFixed(1)} ${baselineY.toFixed(1)} T ${(centerX + halfSpan).toFixed(1)} ${baselineY.toFixed(1)}" fill="none" stroke="#00FFFF" stroke-width="1.8" stroke-dasharray="10,8" />`
      );
      return res;
    }

    pushSingleTag(cx, baselineY, "", clean, anchor);
    return res;
  }

  /**
   * Dibuja una cápsula o cinta adaptable exactamente al ancho y alto del texto
   */
  function buildAdaptiveContainer({ tipo, cx, centerY, textWidth, fontSize, fill, stroke, strokeWidth = 4 }) {
    if (!tipo || tipo === "ninguno" || textWidth <= 0) return "";
    const padX = fontSize * 0.70;
    const boxW = textWidth + padX * 2;
    const boxH = fontSize * 1.42;
    const x0 = cx - boxW / 2;
    const y0 = centerY - boxH / 2;

    if (tipo === "cinta") {
      const notch = boxH * 0.28;
      const pts = [
        `${(x0 - notch * 0.4).toFixed(1)},${y0.toFixed(1)}`,
        `${(x0 + boxW + notch * 0.4).toFixed(1)},${y0.toFixed(1)}`,
        `${(x0 + boxW).toFixed(1)},${(y0 + boxH / 2).toFixed(1)}`,
        `${(x0 + boxW + notch * 0.4).toFixed(1)},${(y0 + boxH).toFixed(1)}`,
        `${(x0 - notch * 0.4).toFixed(1)},${(y0 + boxH).toFixed(1)}`,
        `${x0.toFixed(1)},${(y0 + boxH / 2).toFixed(1)}`
      ].join(" ");
      return `<polygon points="${pts}" fill="${fill}" stroke="${stroke}" stroke-width="${strokeWidth.toFixed(1)}" />`;
    }

    // Pastilla redondeada adaptable
    const rx = boxH / 2;
    return `<rect x="${x0.toFixed(1)}" y="${y0.toFixed(1)}" width="${boxW.toFixed(1)}" height="${boxH.toFixed(1)}" rx="${rx.toFixed(1)}" fill="${fill}" stroke="${stroke}" stroke-width="${strokeWidth.toFixed(1)}" />`;
  }

  /**
   * Dibuja la clásica Barra Comercial Peruana de WhatsApp con ícono redondo sobresaliendo
   */
  function buildWhatsAppPill({ cx, cy, maxW, fontSize, textoContacto, fontFamily, accentColor }) {
    const clean = String(textoContacto || "").trim();
    if (!clean) return { decor: [], text: [] };

    const fs = fitFontSize(clean, maxW * 0.76, fontSize, 16);
    const txtW = estimateTextWidth(clean, fs);
    const pillH = Math.max(44, fs * 1.55);
    const iconR = pillH * 0.64;
    const pillW = Math.min(maxW, Math.max(txtW + iconR * 2.5 + fs * 0.9, pillH * 3.4));
    const pillX = cx - pillW / 2 + iconR * 0.35;
    const pillY = cy - pillH / 2;
    const iconCx = pillX + iconR * 0.25;
    const iconCy = cy;

    const decor = [];
    const text = [];

    // Barra oscura redondeada con borde verde/acento
    decor.push(
      `<rect x="${pillX.toFixed(1)}" y="${pillY.toFixed(1)}" width="${pillW.toFixed(1)}" height="${pillH.toFixed(1)}" rx="${(pillH / 2).toFixed(1)}" fill="#0F172A" stroke="#16A34A" stroke-width="${Math.max(3, pillH * 0.08).toFixed(1)}" />`
    );

    // Círculo verde de WhatsApp sobresaliendo a la izquierda
    decor.push(
      `<circle cx="${iconCx.toFixed(1)}" cy="${iconCy.toFixed(1)}" r="${iconR.toFixed(1)}" fill="#22C55E" stroke="#FFFFFF" stroke-width="${Math.max(4, iconR * 0.14).toFixed(1)}" />`
    );

    // Ícono teléfono vectorial limpio dentro del círculo
    const s = (iconR * 1.15) / 100;
    const txIcon = iconCx - 50 * s;
    const tyIcon = iconCy - 50 * s;
    const waPath = "M37 30 C39 30 41 30 43 34 L47 43 C48 45 47 47 45 49 L42 52 C46 59 51 64 58 67 L61 64 C63 62 65 62 68 63 L76 67 C79 69 79 72 77 75 C75 80 68 83 61 81 C45 78 29 62 26 46 C25 39 30 31 37 30 Z";
    decor.push(
      `<g transform="translate(${txIcon.toFixed(1)},${tyIcon.toFixed(1)}) scale(${s.toFixed(3)})"><path d="${waPath}" fill="#FFFFFF" /></g>`
    );

    const textCenterX = pillX + iconR * 1.15 + (pillW - iconR * 1.15) / 2;
    text.push(
      `<text x="${textCenterX.toFixed(1)}" y="${(cy + fs * 0.35).toFixed(1)}" fill="#FFFFFF" font-family="${escXml(fontFamily)}" font-size="${fs.toFixed(1)}" font-weight="bold" text-anchor="middle">${escXml(clean)}</text>`
    );

    return { decor, text };
  }

  function renderCara(offsetX, vw, vh, params, ladoSoporte, etiquetaCara) {
    const layers = {
      Fondo: [],
      Fondo_Imagen: [],
      Decoracion: [],
      Logo: [],
      Silueta_Texto: [],
      Texto_Principal: [],
      Subtitulo: [],
      Contacto: [],
      Guia_Margen_Eliminar: [],
      Guia_Perforaciones: []
    };

    const apartado = params.apartado || "fachadas";
    const variacion = params.variacion || "centrado";
    const bg = params.color_fondo || "#111111";
    const fg = params.color_texto || "#FFFFFF";
    const accent = params.color_acento || "#D4AF37";
    const font = params.tipografia || "Montserrat";
    const titulo = (params.titulo || "TU NEGOCIO").trim();
    const subtitulo = (params.subtitulo || "").trim();
    const contacto = (params.contacto || "").trim();
    const selloIzq = (params.sello_izquierdo || "").trim();
    const selloDer = (params.sello_derecho || "").trim();

    const formaTexto = params.forma_texto || "recto";
    const curvatura = Math.max(0.10, Math.min(0.70, parseFloat(params.curvatura_texto) || 0.34));
    let estiloBorde = params.borde_texto || "ninguno";
    const colorBorde = params.color_borde_texto || "#000000";
    let contenedorTitulo = params.contenedor_titulo || "ninguno";
    const usarBarraWhatsapp = Boolean(params.barra_whatsapp) || variacion === "impacto_comercial";

    // En las variaciones comerciales activamos silueta automática si el usuario no eligió otra
    if ((variacion === "impacto_comercial" || variacion === "promocion_foto") && estiloBorde === "ninguno") {
      estiloBorde = "grueso";
    }

    const fondoImgB64 = params.fondo_imagen_base64 || "";
    const opacidadVelo = Math.max(0, Math.min(0.85, (parseFloat(params.opacidad_velo_fondo) || 0) / 100));

    const margenCm = Math.max(0.5, parseFloat(params.margen_cm) || 5);
    const margen = Math.max(10, margenCm * 10);
    const marcoTipo = params.marco || "simple";
    const incluirGuias = params.incluir_guias !== false;
    const perforaciones = Boolean(params.guia_perforaciones);
    const logoB64 = params.logo_base64 || "";
    const logoPos = variacion === "promocion_foto" && logoB64 ? "izquierda" : (params.logo_posicion || "izquierda");
    const logoTamanoFactor = parseFloat(params.logo_tamano) || 1.0; // 0.75 pequeño, 1.0 normal, 1.45 grande
    const iconoId = params.icono_senaletica || "salida";
    const iniciales = escXml((params.iniciales || "LP").trim().slice(0, 4));
    const contenedorLogo = params.contenedor_logo || "circulo";

    // 1. Capa Fondo sólido + Fondo Escénico opcional con velo de contraste
    layers.Fondo.push(
      `<rect x="${offsetX.toFixed(1)}" y="0" width="${vw.toFixed(1)}" height="${vh.toFixed(1)}" fill="${bg}" />`
    );

    if (fondoImgB64) {
      layers.Fondo_Imagen.push(
        `<image x="${offsetX.toFixed(1)}" y="0" width="${vw.toFixed(1)}" height="${vh.toFixed(1)}" preserveAspectRatio="xMidYMid slice" href="${fondoImgB64}" xlink:href="${fondoImgB64}" />`
      );
      if (opacidadVelo > 0.01) {
        layers.Fondo_Imagen.push(
          `<rect x="${offsetX.toFixed(1)}" y="0" width="${vw.toFixed(1)}" height="${vh.toFixed(1)}" fill="${bg}" fill-opacity="${opacidadVelo.toFixed(2)}" />`
        );
      }
    }

    let padLeft = margen;
    let padRight = margen;

    if (apartado === "bandera") {
      const soporteW = Math.max(35, Math.min(80, vw * 0.08));
      if (ladoSoporte === "izquierda") {
        layers.Decoracion.push(
          `<rect x="${offsetX.toFixed(1)}" y="0" width="${soporteW.toFixed(1)}" height="${vh.toFixed(1)}" fill="${accent}" fill-opacity="0.25" />`
        );
        if (incluirGuias) {
          layers.Guia_Margen_Eliminar.push(
            `<line x1="${(offsetX + soporteW).toFixed(1)}" y1="0" x2="${(offsetX + soporteW).toFixed(1)}" y2="${vh.toFixed(1)}" stroke="#FF00FF" stroke-width="3" stroke-dasharray="12,8" />`
          );
        }
        padLeft = Math.max(margen, soporteW + 25);
      } else {
        layers.Decoracion.push(
          `<rect x="${(offsetX + vw - soporteW).toFixed(1)}" y="0" width="${soporteW.toFixed(1)}" height="${vh.toFixed(1)}" fill="${accent}" fill-opacity="0.25" />`
        );
        if (incluirGuias) {
          layers.Guia_Margen_Eliminar.push(
            `<line x1="${(offsetX + vw - soporteW).toFixed(1)}" y1="0" x2="${(offsetX + vw - soporteW).toFixed(1)}" y2="${vh.toFixed(1)}" stroke="#FF00FF" stroke-width="3" stroke-dasharray="12,8" />`
          );
        }
        padRight = Math.max(margen, soporteW + 25);
      }
    }

    const safeX = offsetX + padLeft;
    const safeY = margen;
    const safeW = Math.max(60, vw - padLeft - padRight);
    const safeH = Math.max(60, vh - 2 * margen);
    const minDim = Math.min(vw, vh);
    const strokeW = Math.max(3, Number((minDim * 0.012).toFixed(1)));

    // 2. Marcos y franjas según variación
    if (variacion === "marco" || (apartado === "placas" && marcoTipo !== "ninguno")) {
      const mIn = margen * 0.75;
      layers.Decoracion.push(
        `<rect x="${(offsetX + mIn).toFixed(1)}" y="${mIn.toFixed(1)}" width="${(vw - 2 * mIn).toFixed(1)}" height="${(vh - 2 * mIn).toFixed(1)}" fill="none" stroke="${accent}" stroke-width="${strokeW.toFixed(1)}" />`
      );
      if (marcoTipo === "doble" || variacion === "marco") {
        const mIn2 = mIn + strokeW * 2.8;
        layers.Decoracion.push(
          `<rect x="${(offsetX + mIn2).toFixed(1)}" y="${mIn2.toFixed(1)}" width="${(vw - 2 * mIn2).toFixed(1)}" height="${(vh - 2 * mIn2).toFixed(1)}" fill="none" stroke="${accent}" stroke-width="${Math.max(2, strokeW * 0.5).toFixed(1)}" />`
        );
      }
    }

    let bandaH = 0;
    if ((variacion === "banda" || variacion === "promocion_foto") && (contacto || subtitulo)) {
      bandaH = Math.max(75, vh * (variacion === "promocion_foto" ? 0.24 : 0.20));
      layers.Decoracion.push(
        `<rect x="${offsetX.toFixed(1)}" y="${(vh - bandaH).toFixed(1)}" width="${vw.toFixed(1)}" height="${bandaH.toFixed(1)}" fill="${accent}" />`
      );
    }

    let bloqueIzqW = 0;
    if (variacion === "izquierda") {
      bloqueIzqW = Math.max(18, vw * 0.035);
      layers.Decoracion.push(
        `<rect x="${safeX.toFixed(1)}" y="${safeY.toFixed(1)}" width="${bloqueIzqW.toFixed(1)}" height="${(safeH - bandaH * 0.6).toFixed(1)}" fill="${accent}" />`
      );
    }

    // Apartado 5: Logotipos Minimalistas (incluye soporte de sello circular / arco)
    if (apartado === "logotipos") {
      const cx = offsetX + vw / 2;
      const emblemR = Math.min(safeW, safeH) * 0.26;
      const cy = formaTexto === "arco_arriba" ? safeY + safeH * 0.48 : safeY + emblemR + safeH * 0.06;
      const sw = Math.max(4, minDim * 0.016);

      if (contenedorLogo === "cuadrado") {
        const s = emblemR * 1.75;
        layers.Decoracion.push(
          `<rect x="${(cx - s / 2).toFixed(1)}" y="${(cy - s / 2).toFixed(1)}" width="${s.toFixed(1)}" height="${s.toFixed(1)}" rx="${(s * 0.14).toFixed(1)}" fill="none" stroke="${accent}" stroke-width="${sw.toFixed(1)}" />`
        );
      } else if (contenedorLogo === "hexagono") {
        const pts = [];
        for (let i = 0; i < 6; i++) {
          const ang = ((60 * i - 30) * Math.PI) / 180;
          pts.push(`${(cx + emblemR * Math.cos(ang)).toFixed(1)},${(cy + emblemR * Math.sin(ang)).toFixed(1)}`);
        }
        layers.Decoracion.push(
          `<polygon points="${pts.join(" ")}" fill="none" stroke="${accent}" stroke-width="${sw.toFixed(1)}" />`
        );
      } else if (contenedorLogo === "escudo") {
        const r = emblemR;
        const dPath = [
          `M ${cx.toFixed(1)} ${(cy - r).toFixed(1)}`,
          `L ${(cx + r * 0.88).toFixed(1)} ${(cy - r * 0.65).toFixed(1)}`,
          `V ${(cy + r * 0.05).toFixed(1)}`,
          `C ${(cx + r * 0.88).toFixed(1)} ${(cy + r * 0.62).toFixed(1)} ${(cx + r * 0.35).toFixed(1)} ${(cy + r * 0.92).toFixed(1)} ${cx.toFixed(1)} ${(cy + r * 1.05).toFixed(1)}`,
          `C ${(cx - r * 0.35).toFixed(1)} ${(cy + r * 0.92).toFixed(1)} ${(cx - r * 0.88).toFixed(1)} ${(cy + r * 0.62).toFixed(1)} ${(cx - r * 0.88).toFixed(1)} ${(cy + r * 0.05).toFixed(1)}`,
          `V ${(cy - r * 0.65).toFixed(1)} Z`
        ].join(" ");
        layers.Decoracion.push(
          `<path d="${dPath}" fill="none" stroke="${accent}" stroke-width="${sw.toFixed(1)}" />`
        );
      } else {
        layers.Decoracion.push(
          `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${emblemR.toFixed(1)}" fill="none" stroke="${accent}" stroke-width="${sw.toFixed(1)}" />`
        );
      }

      const iniFs = fitFontSize(iniciales, emblemR * 1.45, emblemR * 0.92, 24);
      layers.Logo.push(
        `<text x="${cx.toFixed(1)}" y="${(cy + iniFs * 0.35).toFixed(1)}" fill="${accent}" font-family="${escXml(font)}" font-size="${iniFs.toFixed(1)}" font-weight="bold" text-anchor="middle">${iniciales}</text>`
      );

      const tFs = fitFontSize(titulo, safeW * 0.9, minDim * 0.11, 20);
      const ty = formaTexto === "arco_arriba" ? cy - emblemR - tFs * 0.55 : cy + emblemR + tFs * 1.25;

      const styledLogoTitle = buildStyledText({
        rawText: titulo,
        cx,
        baselineY: ty,
        anchor: "middle",
        fontFamily: font,
        fontSize: tFs,
        fillColor: fg,
        forma: formaTexto,
        curvatura,
        estiloBorde,
        colorBorde
      });
      layers.Silueta_Texto.push(...styledLogoTitle.silhouetteEls);
      layers.Texto_Principal.push(...styledLogoTitle.fillEls);
      if (incluirGuias) layers.Guia_Margen_Eliminar.push(...styledLogoTitle.guideEls);

      if (subtitulo) {
        const sFs = fitFontSize(subtitulo, safeW * 0.85, tFs * 0.48, 15);
        const sy = formaTexto === "arco_arriba" ? cy + emblemR + sFs * 1.35 : ty + sFs * 1.4;
        const subForma = formaTexto === "arco_arriba" ? "arco_abajo" : "recto";
        const styledSub = buildStyledText({
          rawText: subtitulo,
          cx,
          baselineY: sy,
          anchor: "middle",
          fontFamily: font,
          fontSize: sFs,
          fillColor: accent,
          forma: subForma,
          curvatura: curvatura * 0.8,
          estiloBorde: "ninguno",
          colorBorde
        });
        layers.Subtitulo.push(...styledSub.fillEls);
      }
      if (contacto) {
        const cFs = fitFontSize(contacto, safeW * 0.85, tFs * 0.38, 14);
        const cyC = bandaH > 0 ? vh - bandaH * 0.35 : vh - safeY * 1.15;
        const cColor = bandaH > 0 ? bg : fg;
        layers.Contacto.push(
          `<text x="${cx.toFixed(1)}" y="${cyC.toFixed(1)}" fill="${cColor}" font-family="${escXml(font)}" font-size="${cFs.toFixed(1)}" font-weight="bold" text-anchor="middle">${escXml(contacto)}</text>`
        );
      }
    } else {
      // Layout Universal para Fachadas, Bandera, Placas, Señalética y Banners Comerciales
      let contentX = safeX + (bloqueIzqW > 0 ? bloqueIzqW + 28 : 0);
      let contentW = safeW - (bloqueIzqW > 0 ? bloqueIzqW + 28 : 0);
      let contentY = safeY;
      let contentH = safeH - (bandaH > 0 ? bandaH * 0.88 : 0);

      // Reservar espacio inferior si usa Barra Comercial de WhatsApp o Sellos
      const tieneSellos = Boolean(selloIzq || selloDer);
      const waReserveH = usarBarraWhatsapp && contacto && bandaH === 0 ? Math.max(65, vh * 0.16) : 0;
      const sellosReserveH = tieneSellos ? Math.max(48, vh * 0.11) : 0;
      contentH = Math.max(60, contentH - waReserveH - sellosReserveH);

      const iconPath = apartado === "senaletica" ? window.obtenerPathIcono(iconoId) : "";
      const hasVisual = Boolean(logoB64) || Boolean(iconPath);

      if (hasVisual) {
        const baseBox = variacion === "promocion_foto"
          ? Math.min(contentW * 0.38, contentH * 0.88)
          : Math.min(contentW * 0.28, contentH * 0.54);
        const iconBox = Math.min(Math.min(contentW * 0.55, contentH * 0.92), baseBox * logoTamanoFactor);

        let ix = contentX;
        let iy = contentY;
        if (logoPos === "arriba" || (vw < vh * 0.92 && variacion !== "promocion_foto")) {
          // En banner vertical estilo Venta de Gas con impacto_comercial, el producto va al centro y el título arriba
          if (variacion === "impacto_comercial" && vw < vh * 0.95) {
            ix = contentX + (contentW - iconBox) / 2;
            iy = contentY + contentH - iconBox;
            contentH = Math.max(60, contentH - iconBox - contentH * 0.04);
          } else {
            ix = contentX + (contentW - iconBox) / 2;
            iy = contentY + contentH * 0.02;
            contentY = iy + iconBox + contentH * 0.05;
            contentH = Math.max(50, contentH - iconBox - contentH * 0.08);
          }
        } else if (logoPos === "derecha") {
          ix = contentX + contentW - iconBox - 8;
          iy = contentY + (contentH - iconBox) / 2;
          contentW = Math.max(60, contentW - iconBox - 32);
        } else {
          ix = contentX + 8;
          iy = contentY + (contentH - iconBox) / 2;
          contentX += iconBox + 32;
          contentW = Math.max(60, contentW - iconBox - 32);
        }

        if (logoB64) {
          layers.Logo.push(
            `<image x="${ix.toFixed(1)}" y="${iy.toFixed(1)}" width="${iconBox.toFixed(1)}" height="${iconBox.toFixed(1)}" preserveAspectRatio="xMidYMid meet" href="${logoB64}" xlink:href="${logoB64}" />`
          );
        } else if (iconPath) {
          const scaleI = iconBox / 100;
          layers.Logo.push(
            `<g transform="translate(${ix.toFixed(1)},${iy.toFixed(1)}) scale(${scaleI.toFixed(3)})"><path d="${iconPath}" fill="${fg}" /></g>`
          );
        }
      }

      const alignLeft = variacion === "izquierda";
      const anchor = alignLeft ? "start" : "middle";
      const tx = alignLeft ? contentX : contentX + contentW / 2;
      const centerTextX = alignLeft ? contentX + contentW / 2 : tx;

      const desiredTitle = Math.min(contentH * (variacion === "impacto_comercial" ? 0.50 : 0.44), minDim * 0.27);
      const maxTitleW = contenedorTitulo !== "ninguno" ? contentW * 0.84 : contentW * 0.95;
      const tFs = fitFontSize(titulo, maxTitleW, desiredTitle, 20);
      const sFs = subtitulo ? fitFontSize(subtitulo, contentW * 0.90, tFs * 0.44, 15) : 0;
      const cFs = contacto ? fitFontSize(contacto, safeW * 0.90, Math.max(20, tFs * 0.38), 14) : 0;

      const centerY = contentY + contentH * 0.45;
      const titleY = subtitulo ? centerY - sFs * 0.35 : centerY + tFs * 0.32;

      // Contenedor adaptable (cápsula / cinta) detrás del título si está activo y es recto
      if (contenedorTitulo !== "ninguno" && formaTexto === "recto") {
        const estTw = estimateTextWidth(titulo, tFs);
        const capXml = buildAdaptiveContainer({
          tipo: contenedorTitulo,
          cx: alignLeft ? contentX + estTw / 2 : tx,
          centerY: titleY - tFs * 0.34,
          textWidth: estTw,
          fontSize: tFs,
          fill: accent,
          stroke: fg,
          strokeWidth: Math.max(3, strokeW * 0.7)
        });
        if (capXml) layers.Decoracion.push(capXml);
      }

      const titleColorFinal = (contenedorTitulo !== "ninguno" && formaTexto === "recto") ? bg : fg;
      const styledTitle = buildStyledText({
        rawText: titulo,
        cx: tx,
        baselineY: titleY,
        anchor,
        fontFamily: font,
        fontSize: tFs,
        fillColor: titleColorFinal,
        forma: formaTexto,
        curvatura,
        estiloBorde,
        colorBorde
      });

      layers.Silueta_Texto.push(...styledTitle.silhouetteEls);
      layers.Texto_Principal.push(...styledTitle.fillEls);
      if (incluirGuias) layers.Guia_Margen_Eliminar.push(...styledTitle.guideEls);

      let subY = titleY + sFs * 1.32;
      if (variacion === "centrado" && contenedorTitulo === "ninguno") {
        const lineW = Math.min(contentW * 0.38, 360);
        const ly = titleY + Math.max(18, tFs * 0.26);
        layers.Decoracion.push(
          `<line x1="${(tx - lineW / 2).toFixed(1)}" y1="${ly.toFixed(1)}" x2="${(tx + lineW / 2).toFixed(1)}" y2="${ly.toFixed(1)}" stroke="${accent}" stroke-width="${Math.max(3, strokeW).toFixed(1)}" />`
        );
        subY = ly + sFs * 1.18;
      }

      if (subtitulo) {
        if (variacion === "impacto_comercial") {
          // Pastilla adaptable automática para el subtítulo en modo impacto comercial
          const subW = estimateTextWidth(subtitulo, sFs);
          const subCenter = alignLeft ? contentX + subW / 2 : tx;
          const pillSub = buildAdaptiveContainer({
            tipo: "pastilla",
            cx: subCenter,
            centerY: subY - sFs * 0.33,
            textWidth: subW,
            fontSize: sFs,
            fill: accent,
            stroke: fg,
            strokeWidth: Math.max(2.5, strokeW * 0.5)
          });
          if (pillSub) layers.Decoracion.push(pillSub);
          layers.Subtitulo.push(
            `<text x="${tx.toFixed(1)}" y="${subY.toFixed(1)}" fill="${bg}" font-family="${escXml(font)}" font-size="${sFs.toFixed(1)}" font-weight="bold" text-anchor="${anchor}">${escXml(subtitulo)}</text>`
          );
        } else {
          const subColor = apartado === "senaletica" ? fg : accent;
          layers.Subtitulo.push(
            `<text x="${tx.toFixed(1)}" y="${subY.toFixed(1)}" fill="${subColor}" font-family="${escXml(font)}" font-size="${sFs.toFixed(1)}" font-weight="bold" text-anchor="${anchor}">${escXml(subtitulo)}</text>`
          );
        }
      }

      // Sellos promocionales laterales adaptables (ej. "ENTREGA RÁPIDA" | "DIRECTO DE PLANTA")
      if (tieneSellos) {
        const selloCy = safeY + safeH - (bandaH > 0 ? bandaH : waReserveH) - sellosReserveH * 0.52;
        const maxSelloW = safeW * (selloIzq && selloDer ? 0.44 : 0.75);
        const selloBaseFs = Math.max(15, Math.min(minDim * 0.055, tFs * 0.34));

        if (selloIzq && selloDer) {
          const fsL = fitFontSize(selloIzq, maxSelloW * 0.82, selloBaseFs, 13);
          const fsR = fitFontSize(selloDer, maxSelloW * 0.82, selloBaseFs, 13);
          const cxL = safeX + safeW * 0.24;
          const cxR = safeX + safeW * 0.76;

          layers.Decoracion.push(
            buildAdaptiveContainer({
              tipo: "pastilla",
              cx: cxL,
              centerY: selloCy,
              textWidth: estimateTextWidth(selloIzq, fsL),
              fontSize: fsL,
              fill: "#16A34A",
              stroke: "#FFFFFF",
              strokeWidth: 3
            })
          );
          layers.Subtitulo.push(
            `<text x="${cxL.toFixed(1)}" y="${(selloCy + fsL * 0.35).toFixed(1)}" fill="#FFFFFF" font-family="${escXml(font)}" font-size="${fsL.toFixed(1)}" font-weight="bold" text-anchor="middle">${escXml(selloIzq)}</text>`
          );

          layers.Decoracion.push(
            buildAdaptiveContainer({
              tipo: "pastilla",
              cx: cxR,
              centerY: selloCy,
              textWidth: estimateTextWidth(selloDer, fsR),
              fontSize: fsR,
              fill: "#EA580C",
              stroke: "#FFFFFF",
              strokeWidth: 3
            })
          );
          layers.Subtitulo.push(
            `<text x="${cxR.toFixed(1)}" y="${(selloCy + fsR * 0.35).toFixed(1)}" fill="#FFFFFF" font-family="${escXml(font)}" font-size="${fsR.toFixed(1)}" font-weight="bold" text-anchor="middle">${escXml(selloDer)}</text>`
          );
        } else {
          const unico = selloIzq || selloDer;
          const fsU = fitFontSize(unico, maxSelloW * 0.85, selloBaseFs, 14);
          const cxU = offsetX + vw / 2;
          layers.Decoracion.push(
            buildAdaptiveContainer({
              tipo: "pastilla",
              cx: cxU,
              centerY: selloCy,
              textWidth: estimateTextWidth(unico, fsU),
              fontSize: fsU,
              fill: "#16A34A",
              stroke: "#FFFFFF",
              strokeWidth: 3
            })
          );
          layers.Subtitulo.push(
            `<text x="${cxU.toFixed(1)}" y="${(selloCy + fsU * 0.35).toFixed(1)}" fill="#FFFFFF" font-family="${escXml(font)}" font-size="${fsU.toFixed(1)}" font-weight="bold" text-anchor="middle">${escXml(unico)}</text>`
          );
        }
      }

      // Contacto inferior (Franja sólida, Barra comercial WhatsApp o texto limpio)
      if (contacto) {
        if (bandaH > 0) {
          const cxC = offsetX + vw / 2;
          const cyC = vh - bandaH / 2 + cFs * 0.35;
          layers.Contacto.push(
            `<text x="${cxC.toFixed(1)}" y="${cyC.toFixed(1)}" fill="${bg}" font-family="${escXml(font)}" font-size="${cFs.toFixed(1)}" font-weight="bold" text-anchor="middle">${escXml(contacto)}</text>`
          );
        } else if (usarBarraWhatsapp) {
          const waCy = safeY + safeH - waReserveH * 0.48;
          const wa = buildWhatsAppPill({
            cx: offsetX + vw / 2,
            cy: waCy,
            maxW: safeW * 0.94,
            fontSize: Math.max(cFs * 1.15, minDim * 0.075),
            textoContacto: contacto,
            fontFamily: font,
            accentColor: accent
          });
          layers.Decoracion.push(...wa.decor);
          layers.Contacto.push(...wa.text);
        } else {
          const cyC = safeY + safeH - cFs * 0.25;
          layers.Contacto.push(
            `<text x="${centerTextX && !alignLeft ? tx.toFixed(1) : tx.toFixed(1)}" y="${cyC.toFixed(1)}" fill="${fg}" font-family="${escXml(font)}" font-size="${cFs.toFixed(1)}" font-weight="bold" text-anchor="${anchor}">${escXml(contacto)}</text>`
          );
        }
      }
    }

    // 3. Guías de margen para bastidor / ojales
    if (incluirGuias) {
      layers.Guia_Margen_Eliminar.push(
        `<rect x="${(offsetX + margen).toFixed(1)}" y="${margen.toFixed(1)}" width="${Math.max(10, vw - 2 * margen).toFixed(1)}" height="${Math.max(10, vh - 2 * margen).toFixed(1)}" fill="none" stroke="#00FFFF" stroke-width="2" stroke-dasharray="15,10" />`
      );
      if (etiquetaCara) {
        layers.Guia_Margen_Eliminar.push(
          `<text x="${(offsetX + margen + 10).toFixed(1)}" y="${Math.max(22, margen - 10).toFixed(1)}" fill="#00FFFF" font-family="Arial" font-size="20" font-weight="bold">${escXml(etiquetaCara)}</text>`
        );
      }
    }

    // 4. Guías de perforación en Placas (4 círculos a 2.5 cm)
    if (apartado === "placas" && perforaciones) {
      const offsetP = 25.0;
      const radioP = 4.0;
      [
        [offsetX + offsetP, offsetP],
        [offsetX + vw - offsetP, offsetP],
        [offsetX + offsetP, vh - offsetP],
        [offsetX + vw - offsetP, vh - offsetP]
      ].forEach(([px, py]) => {
        layers.Guia_Perforaciones.push(
          `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="${radioP.toFixed(1)}" fill="none" stroke="#FF0055" stroke-width="2" />`
        );
      });
    }

    return layers;
  }

  window.generarSVGCorel = function (params) {
    const anchoCm = Math.max(5, parseFloat(params.ancho_cm) || 300);
    const altoCm = Math.max(5, parseFloat(params.alto_cm) || 100);
    const escala = params.escala || "1:1";
    const apartado = params.apartado || "fachadas";
    const dobleCara = Boolean(params.doble_cara) && apartado === "bandera";
    const ladoSoporte = params.lado_soporte || "izquierda";
    const factorEscala = escala === "1:10" ? 0.1 : 1.0;

    const vwSingle = anchoCm * 10;
    const vh = altoCm * 10;

    let totalWCm, totalHCm, totalVw, merged;

    if (dobleCara) {
      const gapCm = 10;
      const gapUnits = gapCm * 10;
      totalWCm = (anchoCm * 2 + gapCm) * factorEscala;
      totalHCm = altoCm * factorEscala;
      totalVw = vwSingle * 2 + gapUnits;

      const caraA = renderCara(0, vwSingle, vh, params, ladoSoporte, "CARA A");
      const ladoOpuesto = ladoSoporte === "izquierda" ? "derecha" : "izquierda";
      const caraB = renderCara(vwSingle + gapUnits, vwSingle, vh, params, ladoOpuesto, "CARA B (ESPEJO SOPORTE)");

      merged = {};
      Object.keys(caraA).forEach((k) => {
        merged[k] = caraA[k].concat(caraB[k]);
      });
    } else {
      totalWCm = anchoCm * factorEscala;
      totalHCm = altoCm * factorEscala;
      totalVw = vwSingle;
      merged = renderCara(0, vwSingle, vh, params, ladoSoporte, "");
    }

    const wAttr = fmtCm(totalWCm);
    const hAttr = fmtCm(totalHCm);

    const ordenCapas = [
      "Fondo",
      "Fondo_Imagen",
      "Decoracion",
      "Logo",
      "Silueta_Texto",
      "Texto_Principal",
      "Subtitulo",
      "Contacto",
      "Guia_Margen_Eliminar",
      "Guia_Perforaciones"
    ];

    const gruposXml = [];
    ordenCapas.forEach((layerId) => {
      const items = merged[layerId] || [];
      if (layerId === "Guia_Perforaciones" && items.length === 0 && apartado !== "placas") return;
      if ((layerId === "Fondo_Imagen" || layerId === "Silueta_Texto") && items.length === 0) return;

      if (items.length > 0) {
        gruposXml.push(`  <g id="${layerId}">\n    ${items.join("\n    ")}\n  </g>`);
      } else {
        gruposXml.push(`  <g id="${layerId}"></g>`);
      }
    });

    return (
      `<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n` +
      `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="${wAttr}" height="${hAttr}" viewBox="0 0 ${Math.round(totalVw)} ${Math.round(vh)}">\n` +
      gruposXml.join("\n") +
      `\n</svg>`
    );
  };

  window.descargarArchivoSVG = function (svgXml, nombreArchivo) {
    const blob = new Blob([svgXml], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = nombreArchivo || "letrero_coreldraw.svg";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  };

  /**
   * Descarga directa en PDF vectorial con medidas exactas en cm para abrir en CorelDRAW
   */
  window.descargarArchivoPDFCorel = async function (svgXml, nombreArchivo) {
    try {
      const resp = await fetch("/api/desglose-local/svg-a-pdf", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          svg: svgXml,
          nombre: nombreArchivo || "letrero_coreldraw.pdf"
        })
      });
      if (!resp.ok) throw new Error("No se pudo exportar a PDF.");
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = nombreArchivo || "letrero_coreldraw.pdf";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(url), 1800);
    } catch (err) {
      window.mostrarAviso?.(err.message || "Error generando PDF.", "error");
    }
  };

  window.descargarMuestraPNGWhatsApp = function (params, nombreArchivo) {
    const cleanParams = Object.assign({}, params, { incluir_guias: false });
    const svgSinGuias = window.generarSVGCorel(cleanParams);

    const parser = new DOMParser();
    const doc = parser.parseFromString(svgSinGuias, "image/svg+xml");
    const svgEl = doc.documentElement;
    const vb = (svgEl.getAttribute("viewBox") || "0 0 3000 1000").split(/\s+/).map(Number);
    const vbW = vb[2] || 3000;
    const vbH = vb[3] || 1000;

    const maxPx = 1600;
    const scale = maxPx / Math.max(vbW, vbH);
    const canvasW = Math.max(400, Math.round(vbW * scale));
    const canvasH = Math.max(250, Math.round(vbH * scale));

    svgEl.setAttribute("width", `${canvasW}px`);
    svgEl.setAttribute("height", `${canvasH}px`);
    const serialized = new XMLSerializer().serializeToString(svgEl);
    const svgBlob = new Blob([serialized], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(svgBlob);

    const img = new Image();
    img.onload = function () {
      const canvas = document.createElement("canvas");
      canvas.width = canvasW;
      canvas.height = canvasH;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#FFFFFF";
      ctx.fillRect(0, 0, canvasW, canvasH);
      ctx.drawImage(img, 0, 0, canvasW, canvasH);
      URL.revokeObjectURL(url);

      canvas.toBlob(function (pngBlob) {
        if (!pngBlob) return;
        const pngUrl = URL.createObjectURL(pngBlob);
        const a = document.createElement("a");
        a.href = pngUrl;
        a.download = nombreArchivo || "muestra_cliente.png";
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        setTimeout(() => URL.revokeObjectURL(pngUrl), 1500);
      }, "image/png");
    };
    img.src = url;
  };
})();
