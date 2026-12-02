# Proyección de respuestas PQRSDF · Línea Pregrado · Convocatoria 2027-1

Aplicación Streamlit de Sapiencia (Medellín) que genera, a partir de la base de resultados de la
convocatoria, el oficio en Word (.docx) de respuesta a cada PQRSDF de aspirantes de la Línea Pregrado.

La persona usuaria busca al aspirante por número de documento, escribe el radicado, elige la fecha
de generación y el tipo de respuesta, adjunta las imágenes de evidencia y descarga el documento.

## Tipos de respuesta

| Tipo | Plantilla | Imágenes |
|---|---|---|
| NO PRESELECCIONADO POR PUNTO DE CORTE | `plantillas/No_preseleccionado_por_punto_corte.docx` | 2 |
| NO CUMPLE HABILITANTE ART.70 LITERAL B | `plantillas/No_cumple_habilitante_b.docx` | 1 |
| NO CUMPLE HABILITANTE ART.70 LITERALES B Y E | `plantillas/No_cumple_habilitante_b_y_e.docx` | 1 |
| IMPEDIDO ART. 71 LITERAL A | `plantillas/Impedido_literal_a.docx` | 1 |
| IMPEDIDO ART. 71 LITERAL C | `plantillas/impedido_literal_c.docx` | 1 |

## Estructura

```
pqrs.py                   Interfaz Streamlit (punto de entrada)
pqrs_core.py              Lógica: carga/limpieza de datos, números en letras, fechas, generación del .docx
plantillas/               Plantillas Word (docxtpl / Jinja2)
scripts/generar_parquet.py  Convierte el Excel de resultados en el parquet que usa la app
scripts/esquema_2026-2.json Esquema de columnas de referencia (solo nombres y tipos, sin datos)
datos/                    Datos locales (NO se versiona; ver datos/README.md)
tests/                    Pruebas automáticas con datos sintéticos
.streamlit/config.toml    Configuración de Streamlit
.streamlit/secrets.toml.example  Ejemplo de secretos (la contraseña real nunca se versiona)
.github/workflows/pruebas.yml    CI: bloquea archivos de datos y corre las pruebas
```

## Ejecución local

Requiere Python 3.11 o superior (probado con 3.12).

```powershell
python -m venv .venv
```
```powershell
.\.venv\Scripts\Activate.ps1
```
```powershell
pip install -r requirements.txt
```

Coloque `Resultados_Linea_pregrado_2027-1.parquet` en `datos/` y ejecute:

```powershell
streamlit run pqrs.py
```

Si el parquet no está en `datos/`, la app permite subirlo desde la propia interfaz.

### Regenerar el parquet desde el Excel

Coloque el Excel de resultados en `datos/` y ejecute:

```powershell
python scripts/generar_parquet.py
```

El script valida columnas, tipos y documentos duplicados (conserva el último registro) y solo
imprime conteos, nunca filas con datos personales.

### Pruebas

```powershell
pip install -r requirements-dev.txt
```
```powershell
python -m pytest -q
```

Las pruebas usan datos sintéticos; no necesitan la base real.

## Configuración

| Variable / secreto | Descripción | Valor por defecto |
|---|---|---|
| `PQRS_RUTA_RESULTADOS` (variable de entorno) | Ruta del parquet de resultados | `datos/Resultados_Linea_pregrado_2027-1.parquet` |
| `password` en `.streamlit/secrets.toml` o `PQRS_PASSWORD` | Contraseña de acceso a la app | Sin contraseña |

Para activar la contraseña en local copie `.streamlit/secrets.toml.example` como
`.streamlit/secrets.toml` y cambie el valor. Ese archivo está excluido de git.

## Datos personales y seguridad

- La base contiene datos personales y sensibles (documento, dirección, orientación sexual, etc.),
  protegidos por la Ley 1581 de 2012. **Nunca** se versionan: `.gitignore` excluye `datos/`,
  `*.parquet`, `*.xlsx`, `*.xls` y `*.csv`, y el CI falla si alguno llega al repositorio.
- El repositorio debe ser **privado**.
- Despliegue la app con contraseña (o detrás de la autenticación institucional) para que solo el
  equipo autorizado pueda consultar aspirantes.
- No pegue datos reales en issues, pull requests ni capturas de pantalla.

## Despliegue (guía para el administrador de la nube)

1. Clonar el repositorio privado.
2. Instalar dependencias con `pip install -r requirements.txt` (Python 3.12).
3. Entregar el parquet por un canal seguro y ubicarlo en `datos/` o en otra ruta indicada con
   `PQRS_RUTA_RESULTADOS`. Fuera del repositorio es preferible, para que una actualización del
   código no lo toque.
4. Definir la contraseña con `PQRS_PASSWORD` o con `password` en los secretos de la plataforma.
5. Iniciar la app con `streamlit run pqrs.py --server.port <puerto>`. En un servidor propio se
   recomienda ponerla detrás de un proxy con HTTPS.

**Streamlit Community Cloud.** Conectar el repositorio privado, archivo principal `pqrs.py`,
Python 3.12, y en *Advanced settings → Secrets* poner `password = "..."`. Como el parquet no está
en el repositorio, quien use la app debe subirlo desde la interfaz en cada sesión. Si se prefiere
eso, compartir la app solo con los correos autorizados (*Share → Invite viewers*).

**Actualizar la base durante la convocatoria.** Basta con reemplazar el parquet. La app detecta el
cambio por la fecha de modificación del archivo y recarga los datos sin reiniciarse.

## Modificar plantillas

Las plantillas usan la sintaxis de [docxtpl](https://docxtpl.readthedocs.io/): `{{ variable }}`.
Las variables disponibles son las columnas del parquet más:

- `radicado`
- `fecha_generacion` ("1 de diciembre de 2026")
- `fecha_generacion_corta` ("01/12/2026")
- `imagen1` y `imagen2` (esta última solo para punto de corte)

Los puntajes `cal_*` llegan ya en letras mayúsculas, por ejemplo "SETENTA Y DOS (72)".

Si una plantilla usa una variable que no existe en los datos, la app muestra un error en lugar de
generar un documento incompleto. Después de editar una plantilla, corra `python -m pytest -q`.

## Nueva convocatoria

1. Cambiar `PERIODO_CONVOCATORIA` en `pqrs_core.py`.
2. Ajustar rutas y reglas en `scripts/generar_parquet.py` si cambia el Excel.
3. Actualizar las plantillas que indique el área jurídica.
4. Correr las pruebas.
