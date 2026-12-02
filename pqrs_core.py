"""Lógica del generador de oficios PQRSDF (sin Streamlit, para poder probarla).

La interfaz está en pqrs.py.
"""
import os
import re
from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd
from docx.shared import Mm
from docxtpl import DocxTemplate, InlineImage
from num2words import num2words

# Convocatoria vigente
PERIODO_CONVOCATORIA = "2027-1"
ARCHIVO_RESULTADOS = f"Resultados_Linea_pregrado_{PERIODO_CONVOCATORIA}.parquet"

# Carpetas (relativas a este archivo)
BASE_DIR = Path(__file__).parent
DIR_PLANTILLAS = BASE_DIR / "plantillas"
DIR_DATOS = BASE_DIR / "datos"

# Tipos de documento (selectbox, plantilla y lógica de imágenes usan estas constantes)
TIPO_PUNTO_CORTE = "NO PRESELECCIONADO POR PUNTO DE CORTE"
TIPO_HABILITANTE_B = "NO CUMPLE HABILITANTE ART.70 LITERAL B"
TIPO_HABILITANTE_BE = "NO CUMPLE HABILITANTE ART.70 LITERALES B Y E"
TIPO_IMPEDIDO_A = "IMPEDIDO ART. 71 LITERAL A"
TIPO_IMPEDIDO_C = "IMPEDIDO ART. 71 LITERAL C"
PLANTILLAS = {
    TIPO_PUNTO_CORTE: "No_preseleccionado_por_punto_corte.docx",
    TIPO_HABILITANTE_B: "No_cumple_habilitante_b.docx",
    TIPO_HABILITANTE_BE: "No_cumple_habilitante_b_y_e.docx",
    TIPO_IMPEDIDO_A: "Impedido_literal_a.docx",
    TIPO_IMPEDIDO_C: "impedido_literal_c.docx",
}
TIPOS_DOCUMENTO = list(PLANTILLAS)
TIPOS_CON_DOS_IMAGENES = {TIPO_PUNTO_CORTE}

# Columnas que la interfaz usa directamente (las de cada plantilla se validan al generar)
COLUMNAS_REQUERIDAS = [
    "Documento", "Nombre", "fuente_pp", "fuente_ro", "Comuna", "Estrato_pp", "Estrato_ro",
    "cal_total", "punto_corte_pp", "punto_corte_ro",
    "Observaciones Presupuesto Participativo", "Observaciones Recurso Ordinario",
]

MESES_ES = {
    1: "enero", 2: "febrero", 3: "marzo", 4: "abril", 5: "mayo", 6: "junio", 7: "julio",
    8: "agosto", 9: "septiembre", 10: "octubre", 11: "noviembre", 12: "diciembre",
}


def ruta_resultados() -> Path:
    """Ruta del parquet: variable de entorno PQRS_RUTA_RESULTADOS o datos/<ARCHIVO_RESULTADOS>."""
    return Path(os.environ.get("PQRS_RUTA_RESULTADOS") or DIR_DATOS / ARCHIVO_RESULTADOS)


# --- TEMPORAL (contingencia de producción) ------------------------------------------------------
# Base cifrada dentro del repositorio con la llave en el código, para que la app funcione sin
# configuración del servidor. NO es una protección real: quien tenga acceso al repositorio puede
# descifrarla. Retirar en cuanto la base se monte desde Cloud Storage (ver README).
ARCHIVO_CIFRADO = f"resultados_{PERIODO_CONVOCATORIA}.enc"
CLAVE_CIFRADO_TEMPORAL = "0-BbvUVJPQGUtUnvIHKlGq3lVA5SJf2PxyPuc9ELZWQ="


def ruta_cifrado() -> Path:
    """Ruta de la base cifrada: variable PQRS_RUTA_CIFRADO o datos/<ARCHIVO_CIFRADO>."""
    return Path(os.environ.get("PQRS_RUTA_CIFRADO") or DIR_DATOS / ARCHIVO_CIFRADO)


def cifrar_parquet(contenido: bytes, clave: str = CLAVE_CIFRADO_TEMPORAL) -> bytes:
    from cryptography.fernet import Fernet
    return Fernet(clave.encode()).encrypt(contenido)


def descifrar_parquet(contenido: bytes, clave: str = CLAVE_CIFRADO_TEMPORAL) -> bytes:
    from cryptography.fernet import Fernet, InvalidToken
    try:
        return Fernet(clave.encode()).decrypt(contenido)
    except InvalidToken:
        raise RuntimeError("La base cifrada no corresponde a la llave configurada.") from None
# -------------------------------------------------------------------------------------------------


def descargar_parquet(url: str, token: str | None = None, timeout: int = 120) -> bytes:
    """Descarga el parquet desde un almacenamiento privado (URL configurada por el administrador).

    Si hay token se envía como 'Authorization: Bearer <token>' (sirve para la API de GitHub,
    raw.githubusercontent.com y la mayoría de servicios). Los errores no incluyen la URL,
    porque puede contener credenciales.
    """
    from urllib.error import HTTPError, URLError
    from urllib.request import Request, urlopen

    encabezados = {"User-Agent": "pqrs-sapiencia"}
    if token:
        encabezados["Authorization"] = f"Bearer {token}"
    if "api.github.com" in url:
        encabezados["Accept"] = "application/vnd.github.raw"
    try:
        with urlopen(Request(url, headers=encabezados), timeout=timeout) as respuesta:
            return respuesta.read()
    except HTTPError as e:
        raise RuntimeError(f"El almacenamiento de datos respondió con el código {e.code}.") from None
    except URLError as e:
        raise RuntimeError(f"No fue posible conectarse al almacenamiento de datos ({e.reason}).") from None


def hoy_bogota() -> date:
    """Fecha actual en America/Bogota (UTC-5, sin horario de verano)."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/Bogota")).date()
    except Exception:
        return datetime.now(timezone(timedelta(hours=-5))).date()


def fecha_larga(f: date) -> str:
    return f"{f.day} de {MESES_ES[f.month]} de {f.year}"


def fecha_corta(f: date) -> str:
    return f"{f.day:02d}/{f.month:02d}/{f.year}"


def normalizar_documento(texto) -> str:
    """Deja solo los dígitos (quita espacios, puntos, comas, etc.)."""
    return re.sub(r"\D", "", str(texto or ""))


def sanear_nombre_archivo(texto) -> str:
    return re.sub(r'[\\/:*?"<>|]', "", str(texto)).strip()


def letras_mayusculas(texto: str) -> str:
    """'setenta y dos' -> 'SETENTA Y DOS'."""
    return " ".join(texto.split()).upper()


def formato_numero(n):
    """72 -> 'SETENTA Y DOS (72)'; 7.5 -> 'SIETE COMA CINCO (7,5)'; texto no numérico se deja igual."""
    if n is None or n is pd.NA:
        return ""
    try:
        n = float(n)
    except (TypeError, ValueError):
        return n
    if np.isnan(n):
        return ""
    try:
        if n.is_integer():
            n = int(n)
            return f"{letras_mayusculas(num2words(n, lang='es'))} ({n})"
        texto = num2words(n, lang="es").replace(" punto ", " coma ")
        return f"{letras_mayusculas(texto)} ({str(n).replace('.', ',')})"
    except Exception:
        return str(n)


def preparar_datos(df: pd.DataFrame) -> pd.DataFrame:
    """Valida columnas y normaliza el DataFrame de resultados. Lanza ValueError si faltan columnas."""
    faltantes = [c for c in COLUMNAS_REQUERIDAS if c not in df.columns]
    if faltantes:
        raise ValueError(f"el archivo de resultados no tiene las columnas requeridas: {', '.join(faltantes)}")
    df = df.copy()
    df["Nombre"] = df["Nombre"].astype("string").fillna("").str.upper()
    df["Documento"] = df["Documento"].astype("string").fillna("").map(normalizar_documento)
    columnas_numericas = df.select_dtypes(include=["number"]).columns
    df[columnas_numericas] = df[columnas_numericas].fillna(0)
    columnas_texto = df.select_dtypes(include=["string", "object"]).columns
    df[columnas_texto] = df[columnas_texto].fillna("")
    return df


def generar_documento(tipo_documento, row, radicado, fecha_generacion, imagen1=None, imagen2=None,
                      dir_plantillas: Path = DIR_PLANTILLAS) -> BytesIO:
    """Rellena la plantilla del tipo indicado con la fila del aspirante y devuelve el .docx en memoria.

    imagen1/imagen2: objetos con .getvalue() (p. ej. UploadedFile de Streamlit) o None.
    """
    # Nunca enviar pd.NA/NaN a la plantilla; los cal_* van en letras
    context = {}
    for key, valor in row.to_dict().items():
        if valor is None or valor is pd.NA or (isinstance(valor, float) and np.isnan(valor)):
            valor = ""
        if key.startswith("cal"):
            valor = formato_numero(valor)
        context[key] = valor

    # Puntos de corte en letras: "111 puntos ... y 133 por ..." -> "CIENTO ONCE (111) PUNTOS ... y CIENTO TREINTA Y TRES (133) PUNTOS por ..."
    if context.get("comentario_ptc"):
        context["comentario_ptc"] = re.sub(
            r"(\d+)(?: puntos)?", lambda m: f"{formato_numero(m.group(1))} PUNTOS", str(context["comentario_ptc"])
        )

    context["radicado"] = radicado
    context["fecha_generacion"] = fecha_larga(fecha_generacion)
    context["fecha_generacion_corta"] = fecha_corta(fecha_generacion)

    doc = DocxTemplate(Path(dir_plantillas) / PLANTILLAS[tipo_documento])

    context["imagen1"] = ""
    context["imagen2"] = ""
    if imagen1 is not None:
        context["imagen1"] = InlineImage(doc, BytesIO(imagen1.getvalue()), width=Mm(120))
    # imagen2 solo aplica a las plantillas con dos imágenes (punto de corte)
    if tipo_documento in TIPOS_CON_DOS_IMAGENES and imagen2 is not None:
        context["imagen2"] = InlineImage(doc, BytesIO(imagen2.getvalue()), width=Mm(120))

    # Evitar oficios con campos en blanco: toda variable de la plantilla debe tener dato
    sin_dato = sorted(v for v in doc.get_undeclared_template_variables() if v not in context)
    if sin_dato:
        raise ValueError(
            f"la plantilla {PLANTILLAS[tipo_documento]} usa variables que no están en los resultados: {', '.join(sin_dato)}"
        )

    doc.render(context)
    buffer = BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer
