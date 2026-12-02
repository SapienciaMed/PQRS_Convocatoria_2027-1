"""Interfaz Streamlit del generador de oficios PQRSDF (Línea Pregrado, Sapiencia).

Ejecutar con:  streamlit run pqrs.py
"""
import hmac
import os
import re
from io import BytesIO

import pandas as pd
import streamlit as st

from pqrs_core import (
    ARCHIVO_RESULTADOS, PERIODO_CONVOCATORIA, TIPOS_CON_DOS_IMAGENES, TIPOS_DOCUMENTO,
    descargar_parquet, descifrar_parquet, fecha_corta, fecha_larga, generar_documento, hoy_bogota,
    normalizar_documento, preparar_datos, ruta_cifrado, ruta_resultados, sanear_nombre_archivo,
)

# Configuración inicial
st.set_page_config(page_title="Generador PQRS Convocatorias", layout="wide")

# Título principal
st.title("📄 Generador de PQRS para Convocatorias de Línea Pregrado")
st.subheader(f"Sapiencia - Medellín · Convocatoria {PERIODO_CONVOCATORIA}")


def leer_secreto(nombre):
    """Lee un valor de .streamlit/secrets.toml o de la variable de entorno PQRS_<NOMBRE>."""
    try:
        valor = st.secrets.get(nombre)
    except Exception:  # no hay archivo de secretos
        valor = None
    return valor or os.environ.get(f"PQRS_{nombre.upper()}")


def verificar_acceso():
    """Pide contraseña si está configurada (secreto 'password' o variable PQRS_PASSWORD)."""
    clave = leer_secreto("password")
    if not clave or st.session_state.get("acceso_ok"):
        return
    ingresada = st.text_input("Contraseña de acceso:", type="password", key="clave_acceso")
    if ingresada and hmac.compare_digest(ingresada, str(clave)):
        st.session_state["acceso_ok"] = True
        st.session_state.pop("clave_acceso", None)
        st.rerun()
    if ingresada:
        st.error("❌ Contraseña incorrecta.")
    st.stop()


# Carga de datos. La base nunca la suben los usuarios: la configura el administrador.
#  1) Archivo en el servidor: PQRS_RUTA_RESULTADOS o datos/<ARCHIVO_RESULTADOS>
#     (la caché depende de la fecha de modificación, así que reemplazar el archivo basta).
#  2) Almacenamiento privado: secreto 'datos_url' (y 'datos_token' si requiere autenticación).
#     Se descarga una vez y se guarda en caché por MINUTOS_CACHE_REMOTA minutos.
MINUTOS_CACHE_REMOTA = 60


@st.cache_data(show_spinner="Cargando base de resultados...")
def cargar_datos(ruta_parquet: str, fecha_modificacion: float):
    return preparar_datos(pd.read_parquet(ruta_parquet))


@st.cache_data(show_spinner="Cargando base de resultados...")
def cargar_datos_cifrados(ruta_cifrado: str, fecha_modificacion: float):
    # TEMPORAL: base cifrada incluida en el repositorio (ver pqrs_core.ARCHIVO_CIFRADO)
    with open(ruta_cifrado, "rb") as f:
        return preparar_datos(pd.read_parquet(BytesIO(descifrar_parquet(f.read()))))


@st.cache_data(ttl=MINUTOS_CACHE_REMOTA * 60, show_spinner="Descargando base de resultados...")
def cargar_datos_remotos(url: str, token: str | None):
    return preparar_datos(pd.read_parquet(BytesIO(descargar_parquet(url, token))))


def obtener_datos():
    ruta = ruta_resultados()
    url = leer_secreto("datos_url")
    try:
        if ruta.exists():
            return cargar_datos(str(ruta), ruta.stat().st_mtime), ruta.name
        if url:
            return cargar_datos_remotos(str(url), leer_secreto("datos_token")), ARCHIVO_RESULTADOS
        cifrado = ruta_cifrado()
        if cifrado.exists():
            return cargar_datos_cifrados(str(cifrado), cifrado.stat().st_mtime), ARCHIVO_RESULTADOS
        st.error(
            f"❌ La base de resultados de la convocatoria {PERIODO_CONVOCATORIA} no está disponible "
            "en el servidor. Comuníquese con el administrador de la aplicación."
        )
    except ValueError as e:
        st.error(f"❌ {e}")
    except Exception as e:
        st.error(f"❌ Error al cargar la base de resultados: {e}")
    return None, None


verificar_acceso()
df, origen_datos = obtener_datos()

if df is not None:
    st.success(f"Base de datos de la convocatoria {PERIODO_CONVOCATORIA} cargada ({origen_datos}) con {len(df)} registros")

    # Búsqueda por documento
    doc_busqueda = st.text_input("Ingrese el número de documento a buscar:")
    doc_normalizado = normalizar_documento(doc_busqueda)
    resultado = df[df['Documento'] == doc_normalizado] if doc_normalizado else pd.DataFrame()

    if not resultado.empty:
        row = resultado.iloc[0]
        st.success(f"Aspirante encontrado: {row['Nombre']}")

        # Mostrar información básica
        col1, col2, col3 = st.columns(3)
        with col1:
            st.info(f"**Documento:** {row['Documento']}")
            st.info(f"**Nombre:** {row['Nombre']}")
            st.info(f"**Fuente de financiación PP:** {row['fuente_pp']}")
            st.info(f"**Fuente de financiación RO:** {row['fuente_ro']}")
        with col2:
            st.info(f"**Comuna:** {row['Comuna']}")
            st.info(f"**Estrato PP:** {row['Estrato_pp']}")
            st.info(f"**Estrato RO:** {row['Estrato_ro']}")
            st.info(f"**Puntaje total:** {row['cal_total']}")
        with col3:
            st.info(f"**Puntaje de corte PP:** {row['punto_corte_pp']}")
            st.info(f"**RESULTADO CONVOCATORIA PP:** {row['Observaciones Presupuesto Participativo']}")
            st.info(f"**Puntaje de corte RO:** {row['punto_corte_ro']}")
            st.info(f"**RESULTADO CONVOCATORIA RO:** {row['Observaciones Recurso Ordinario']}")

        # Sección para ingreso del radicado y la fecha
        st.divider()
        st.subheader("📋 Información de la PQR")

        col_rad, col_fecha = st.columns(2)
        with col_rad:
            radicado = st.text_input(
                "Ingrese el número de radicado de la PQR:",
                placeholder="Ej: 2025-1244797-1",
                help="Este número aparecerá en el documento generado como {{radicado}}",
                key="radicado",
            )
        with col_fecha:
            fecha_generacion = st.date_input(
                "Fecha de generación de la petición:",
                value=hoy_bogota(),
                format="DD/MM/YYYY",
                help="Disponible en la plantilla como {{fecha_generacion}} y {{fecha_generacion_corta}}",
                key="fecha_generacion",
            )

        # Selección de documento a generar
        tipo_documento = st.selectbox(
            "Seleccione el tipo de documento a generar:",
            TIPOS_DOCUMENTO,
            key="tipo_documento",
        )
        tipo_key = re.sub(r"\W+", "_", tipo_documento)

        # Sección para carga de imágenes (opcional)
        st.divider()
        st.subheader("🖼️ Adjuntar imagenes en la PQRSDF")

        if tipo_documento in TIPOS_CON_DOS_IMAGENES:
            st.info("💡 Para este tipo de documento, se requieren dos imágenes como evidencia")
            col_img1, col_img2 = st.columns(2)

            with col_img1:
                imagen1 = st.file_uploader(
                    "Adjunte imagen del puntaje clúster:",
                    type=['png', 'jpg', 'jpeg', 'bmp', 'gif'],
                    help="Suba una imagen como evidencia complementaria",
                    key=f"imagen1_{tipo_key}",
                )
                if imagen1:
                    st.image(imagen1, caption="Vista previa imagen del puntaje clúster:", width=200)

            with col_img2:
                imagen2 = st.file_uploader(
                    "Adjunte imagen del puntaje total:",
                    type=['png', 'jpg', 'jpeg', 'bmp', 'gif'],
                    help="Suba una segunda imagen como evidencia complementaria",
                    key=f"imagen2_{tipo_key}",
                )
                if imagen2:
                    st.image(imagen2, caption="Vista previa imagen del puntaje total", width=200)

        else:
            st.info("💡 Para este tipo de documento, se recomienda adjuntar evidencia de la situación")

            imagen1 = st.file_uploader(
                "Adjunte imagen de evidencia:",
                type=['png', 'jpg', 'jpeg', 'bmp', 'gif'],
                help="Suba una imagen como evidencia (opcional)",
                key=f"imagen1_{tipo_key}",
            )
            if imagen1:
                st.image(imagen1, caption="Vista previa de la evidencia", width=200)

            imagen2 = None

        # Generar documento con validación
        st.divider()

        if st.button("📄 Generar Documento", type="primary"):
            st.session_state.pop("documento_generado", None)
            if not radicado.strip():
                st.error("❌ Por favor ingrese el número de radicado antes de generar el documento.")
            elif not fecha_generacion:
                st.error("❌ Por favor seleccione la fecha de generación de la petición.")
            else:
                try:
                    with st.spinner("Generando documento..."):
                        buffer = generar_documento(tipo_documento, row, radicado.strip(), fecha_generacion, imagen1, imagen2)
                        nombre_doc = sanear_nombre_archivo(
                            f"{tipo_documento.replace(' ', '_')}-{row['Documento']}-{row['Nombre'][:30]}.docx"
                        )

                    if tipo_documento in TIPOS_CON_DOS_IMAGENES:
                        evidencias_text = f"Evidencias adjuntas: {bool(imagen1)} clúster, {bool(imagen2)} total"
                    else:
                        evidencias_text = f"Evidencia adjunta: {bool(imagen1)}"

                    # Guardar en session_state para que la descarga sobreviva al re-run de Streamlit
                    st.session_state["documento_generado"] = {
                        "clave": (row['Documento'], tipo_documento),
                        "datos": buffer.getvalue(),
                        "nombre": nombre_doc,
                        "resumen": f"""
                    **Resumen del documento generado:**
                    - Tipo: {tipo_documento}
                    - Aspirante: {row['Nombre']}
                    - Documento: {row['Documento']}
                    - Radicado PQR: {radicado.strip()}
                    - Fecha de generación: {fecha_larga(fecha_generacion)} ({fecha_corta(fecha_generacion)})
                    - {evidencias_text}
                    """,
                    }

                except Exception as e:
                    st.error(f"❌ Error al generar el documento: {str(e)}")
                    st.info("⚠️ Asegúrese de que las plantillas tengan los marcadores correctos para radicado e imágenes.")

        generado = st.session_state.get("documento_generado")
        if generado and generado["clave"] == (row['Documento'], tipo_documento):
            st.success("✅ Documento generado exitosamente!")

            st.download_button(
                label="⬇️ Descargar Documento",
                data=generado["datos"],
                file_name=generado["nombre"],
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                key="descargar_documento",
            )

            st.info(generado["resumen"])

    elif doc_busqueda:
        st.warning("⚠️ No se encontró ningún aspirante con ese documento")
