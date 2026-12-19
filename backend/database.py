import sqlite3
from typing import List, Optional, Dict, Any
from backend.config import DB_PATH

ESTILOS_SEMILLA = [
    {
        "nombre": "Ferretería Industrial Alto Contraste",
        "apartado": "fachadas",
        "color_fondo": "#1E2229",
        "color_texto": "#FACC15",
        "color_acento": "#FFFFFF",
        "tipografia": "Bebas Neue",
        "marco": "simple",
        "variacion_preferida": "banda",
        "proporcion": "3:1",
        "notas": "Ideal para avenidas comerciales en Juliaca, máxima lectura a distancia.",
        "imagen_referencia": "",
        "es_semilla": 1,
    },
    {
        "nombre": "Comercial Azul Marino Limpio",
        "apartado": "fachadas",
        "color_fondo": "#FFFFFF",
        "color_texto": "#0A2540",
        "color_acento": "#1D4ED8",
        "tipografia": "Montserrat",
        "marco": "simple",
        "variacion_preferida": "izquierda",
        "proporcion": "2.5:1",
        "notas": "Clínicas, distribuidoras, academias y oficinas comerciales.",
        "imagen_referencia": "",
        "es_semilla": 1,
    },
    {
        "nombre": "Bandera Botica / Comercio Rojo Vivo",
        "apartado": "bandera",
        "color_fondo": "#C8102E",
        "color_texto": "#FFFFFF",
        "color_acento": "#FFD100",
        "tipografia": "Impact",
        "marco": "simple",
        "variacion_preferida": "centrado",
        "proporcion": "1:1",
        "notas": "Palabras cortas de impacto para letreros esquinados doble cara.",
        "imagen_referencia": "",
        "es_semilla": 1,
    },
    {
        "nombre": "Placa Abogado Acrílico Negro & Oro",
        "apartado": "placas",
        "color_fondo": "#111111",
        "color_texto": "#FFFFFF",
        "color_acento": "#D4AF37",
        "tipografia": "Montserrat",
        "marco": "doble",
        "variacion_preferida": "marco",
        "proporcion": "4:3",
        "notas": "Estudios jurídicos, notarías, contadores y placas recordatorias.",
        "imagen_referencia": "",
        "es_semilla": 1,
    },
    {
        "nombre": "Placa Consultorio Médico Blanco & Azul",
        "apartado": "placas",
        "color_fondo": "#FFFFFF",
        "color_texto": "#0F172A",
        "color_acento": "#0284C7",
        "tipografia": "Montserrat",
        "marco": "simple",
        "variacion_preferida": "centrado",
        "proporcion": "4:3",
        "notas": "Consultorios odontológicos y médicos con pernos distanciadores.",
        "imagen_referencia": "",
        "es_semilla": 1,
    },
    {
        "nombre": "Señal Evacuación INDECI Perú",
        "apartado": "senaletica",
        "color_fondo": "#008F39",
        "color_texto": "#FFFFFF",
        "color_acento": "#FFFFFF",
        "tipografia": "Arial Black",
        "marco": "simple",
        "variacion_preferida": "centrado",
        "proporcion": "3:2",
        "notas": "Normativa NTP 399.010-1 para locales comerciales e instituciones.",
        "imagen_referencia": "",
        "es_semilla": 1,
    },
    {
        "nombre": "Emblema Minimalista Dorado & Negro",
        "apartado": "logotipos",
        "color_fondo": "#111111",
        "color_texto": "#FFFFFF",
        "color_acento": "#D4AF37",
        "tipografia": "Oswald",
        "marco": "doble",
        "variacion_preferida": "centrado",
        "proporcion": "1:1",
        "notas": "Monograma vectorial rápido listo para corte en vinilo o láser.",
        "imagen_referencia": "",
        "es_semilla": 1,
    },
]


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS estilos_taller (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                apartado TEXT NOT NULL,
                color_fondo TEXT NOT NULL,
                color_texto TEXT NOT NULL,
                color_acento TEXT NOT NULL,
                tipografia TEXT NOT NULL,
                marco TEXT NOT NULL DEFAULT 'simple',
                variacion_preferida TEXT NOT NULL DEFAULT 'centrado',
                proporcion TEXT DEFAULT '',
                notas TEXT DEFAULT '',
                imagen_referencia TEXT DEFAULT '',
                es_semilla INTEGER DEFAULT 0,
                creado_en TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cur.execute("SELECT COUNT(*) AS total FROM estilos_taller")
        total = cur.fetchone()["total"]
        if total == 0:
            for est in ESTILOS_SEMILLA:
                cur.execute(
                    """
                    INSERT INTO estilos_taller (
                        nombre, apartado, color_fondo, color_texto, color_acento,
                        tipografia, marco, variacion_preferida, proporcion, notas,
                        imagen_referencia, es_semilla
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        est["nombre"],
                        est["apartado"],
                        est["color_fondo"],
                        est["color_texto"],
                        est["color_acento"],
                        est["tipografia"],
                        est["marco"],
                        est["variacion_preferida"],
                        est["proporcion"],
                        est["notas"],
                        est["imagen_referencia"],
                        est["es_semilla"],
                    ),
                )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS disenos_canva (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT UNIQUE NOT NULL,
                titulo TEXT NOT NULL,
                estado TEXT NOT NULL DEFAULT 'procesando',
                design_id TEXT DEFAULT '',
                edit_url TEXT DEFAULT '',
                archivo_origen TEXT DEFAULT '',
                imagen_generada TEXT DEFAULT '',
                tipo_trabajo TEXT DEFAULT 'desglose',
                conversation_id TEXT DEFAULT '',
                detalle TEXT DEFAULT '',
                creado_en TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        for col_sql in [
            "ALTER TABLE disenos_canva ADD COLUMN imagen_generada TEXT DEFAULT ''",
            "ALTER TABLE disenos_canva ADD COLUMN tipo_trabajo TEXT DEFAULT 'desglose'",
            "ALTER TABLE disenos_canva ADD COLUMN pdf_editable TEXT DEFAULT ''",
        ]:
            try:
                cur.execute(col_sql)
            except sqlite3.OperationalError:
                pass
        cur.execute("SELECT COUNT(*) AS total FROM disenos_canva")
        if cur.fetchone()["total"] == 0:
            cur.execute(
                """
                INSERT INTO disenos_canva (
                    job_id, titulo, estado, design_id, edit_url, archivo_origen, detalle
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "canva_inicial_venta_gas",
                    "Banner Venta de Gas - Limagas y Hogas (Desglosado)",
                    "completado",
                    "DAHdYyaRXtw",
                    "https://canva.link/rfob9mv0kexf2ei",
                    "",
                    "Desglosado en capas editables en Canva",
                ),
            )
        conn.commit()
    finally:
        conn.close()


def listar_estilos(apartado: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        cur = conn.cursor()
        if apartado and apartado != "todos":
            cur.execute(
                "SELECT * FROM estilos_taller WHERE apartado = ? ORDER BY es_semilla ASC, id DESC",
                (apartado,),
            )
        else:
            cur.execute(
                "SELECT * FROM estilos_taller ORDER BY es_semilla ASC, id DESC"
            )
        rows = cur.fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def crear_estilo(data: Dict[str, Any]) -> Dict[str, Any]:
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO estilos_taller (
                nombre, apartado, color_fondo, color_texto, color_acento,
                tipografia, marco, variacion_preferida, proporcion, notas,
                imagen_referencia, es_semilla
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (
                data.get("nombre", "Estilo Personalizado").strip(),
                data.get("apartado", "fachadas").strip(),
                data.get("color_fondo", "#111111").strip(),
                data.get("color_texto", "#FFFFFF").strip(),
                data.get("color_acento", "#D4AF37").strip(),
                data.get("tipografia", "Montserrat").strip(),
                data.get("marco", "simple").strip(),
                data.get("variacion_preferida", "centrado").strip(),
                data.get("proporcion", "").strip(),
                data.get("notas", "").strip(),
                data.get("imagen_referencia", "").strip(),
            ),
        )
        conn.commit()
        nuevo_id = cur.lastrowid
        cur.execute("SELECT * FROM estilos_taller WHERE id = ?", (nuevo_id,))
        return dict(cur.fetchone())
    finally:
        conn.close()


def eliminar_estilo(estilo_id: int) -> bool:
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM estilos_taller WHERE id = ?", (estilo_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


# ----------------- Historial de Diseños Desglosados en Canva -----------------


def listar_disenos_canva() -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM disenos_canva ORDER BY id DESC LIMIT 30")
        return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def crear_trabajo_canva(
    job_id: str,
    titulo: str,
    estado: str,
    archivo_origen: str = "",
    conversation_id: str = "",
    detalle: str = "",
    imagen_generada: str = "",
    tipo_trabajo: str = "desglose",
) -> Dict[str, Any]:
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO disenos_canva (
                job_id, titulo, estado, archivo_origen, imagen_generada, tipo_trabajo, conversation_id, detalle
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (job_id, titulo, estado, archivo_origen, imagen_generada, tipo_trabajo, conversation_id, detalle),
        )
        conn.commit()
        cur.execute("SELECT * FROM disenos_canva WHERE job_id = ?", (job_id,))
        return dict(cur.fetchone())
    finally:
        conn.close()


def actualizar_trabajo_canva(
    job_id: str,
    estado: Optional[str] = None,
    design_id: Optional[str] = None,
    edit_url: Optional[str] = None,
    imagen_generada: Optional[str] = None,
    pdf_editable: Optional[str] = None,
    conversation_id: Optional[str] = None,
    detalle: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        cur = conn.cursor()
        campos = []
        valores = []
        for col, val in [
            ("estado", estado),
            ("design_id", design_id),
            ("edit_url", edit_url),
            ("imagen_generada", imagen_generada),
            ("pdf_editable", pdf_editable),
            ("conversation_id", conversation_id),
            ("detalle", detalle),
        ]:
            if val is not None:
                campos.append(f"{col} = ?")
                valores.append(val)
        if campos:
            valores.append(job_id)
            cur.execute(
                f"UPDATE disenos_canva SET {', '.join(campos)} WHERE job_id = ?",
                valores,
            )
            conn.commit()
        cur.execute("SELECT * FROM disenos_canva WHERE job_id = ?", (job_id,))
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def obtener_trabajo_canva(job_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM disenos_canva WHERE job_id = ?", (job_id,))
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def eliminar_trabajo_canva(job_id: str) -> bool:
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM disenos_canva WHERE job_id = ?", (job_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()
