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
Dockerfile, .dockerignore, cloudbuild.yaml  Imagen y despliegue en Google Cloud Run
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

Los usuarios nunca suben la base: si el parquet no está en `datos/` (ni configurado como se indica
en *Configuración*), la app muestra un aviso para contactar al administrador.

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
| `datos_url` o `PQRS_DATOS_URL` | URL privada de donde se descarga el parquet si no existe el archivo local | Sin URL |
| `datos_token` o `PQRS_DATOS_TOKEN` | Token de solo lectura para esa URL (se envía como `Authorization: Bearer`) | Sin token |

Orden de carga: primero el archivo local; si no existe, la URL. La descarga queda en caché 60
minutos, así que una base actualizada en el almacenamiento se refleja como máximo una hora después
(o de inmediato al reiniciar la app).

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

La base de resultados la provee siempre el servidor. Los usuarios no pueden subirla.

> ⚠️ **Contingencia temporal (diciembre de 2026).** Mientras se configura Cloud Storage, el
> repositorio incluye la base cifrada `datos/resultados_2027-1.enc`, y la llave está en
> `pqrs_core.py` (`CLAVE_CIFRADO_TEMPORAL`). La app la usa solo si no encuentra el parquet ni
> `datos_url`. **No es una protección real**: cualquiera con acceso al repositorio puede descifrarla.
> Para actualizarla, ejecute `python scripts/cifrar_parquet.py` y luego haga commit y push.
>
> **Retiro:**
> 1. Configurar Cloud Storage (pasos de abajo).
> 2. Borrar el `.enc`, `scripts/cifrar_parquet.py`, el bloque TEMPORAL de `pqrs_core.py` y `pqrs.py`,
>    `cryptography` de `requirements.txt` y las excepciones de `.gitignore` y `.dockerignore`.
> 3. Eliminar el archivo también del **historial** del repositorio, por ejemplo recreando el
>    repositorio o con `git filter-repo --path datos/resultados_2027-1.enc --invert-paths`
>    seguido de un force push, porque la llave queda en el historial.

### Google Cloud Run (el que usa Sapiencia)

`cloudbuild.yaml` construye la imagen con el `Dockerfile` y la despliega en Cloud Run. La imagen
**no** contiene la base de resultados (`.dockerignore` la excluye). La base se monta desde un
bucket privado de Cloud Storage. Esto se configura una sola vez, porque los siguientes
`gcloud run deploy` de Cloud Build conservan los volúmenes, variables y secretos del servicio.

1. Crear un bucket privado en la misma región (`us-central1`) y subir el parquet:

   ```bash
   gcloud storage buckets create gs://<BUCKET> --location=us-central1 --uniform-bucket-level-access --public-access-prevention
   gcloud storage cp Resultados_Linea_pregrado_2027-1.parquet gs://<BUCKET>/
   ```
2. Dar lectura del bucket a la cuenta de servicio con la que corre el servicio de Cloud Run:

   ```bash
   gcloud storage buckets add-iam-policy-binding gs://<BUCKET> --member=serviceAccount:<CUENTA_DE_SERVICIO> --role=roles/storage.objectViewer
   ```
3. (Recomendado) Guardar la contraseña de la app en Secret Manager y dar a la misma cuenta de
   servicio el rol `roles/secretmanager.secretAccessor`:

   ```bash
   printf '%s' '<CONTRASEÑA>' | gcloud secrets create pqrs-password --data-file=-
   ```
4. Montar el bucket y apuntar la app al archivo:

   ```bash
   gcloud run services update <SERVICIO> --region=us-central1 \
     --add-volume=name=datos,type=cloud-storage,bucket=<BUCKET>,readonly=true \
     --add-volume-mount=volume=datos,mount-path=/datos \
     --update-env-vars=PQRS_RUTA_RESULTADOS=/datos/Resultados_Linea_pregrado_2027-1.parquet \
     --update-secrets=PQRS_PASSWORD=pqrs-password:latest
   ```

Para **actualizar la base** basta con volver a ejecutar `gcloud storage cp` sobre el mismo nombre.
La app detecta el cambio por la fecha de modificación y recarga los datos sin redesplegar.

Si el contenedor no puede leer el archivo montado por permisos de usuario, agregue a la opción
`--add-volume` el parámetro `mount-options="uid=1000;gid=1000"`. El usuario `appuser` de la imagen
tiene uid 1000.

### Otras plataformas

**Servidor propio.** Instalar con `pip install -r requirements.txt` (Python 3.12). Ubicar el parquet
fuera del repositorio e indicarlo con `PQRS_RUTA_RESULTADOS`. Definir `PQRS_PASSWORD` y ejecutar
`streamlit run pqrs.py --server.port <puerto>` detrás de un proxy con HTTPS.

**Streamlit Community Cloud** (no permite copiar archivos al servidor):

1. Crear un repositorio **privado aparte, solo para datos** (por ejemplo `pqrs-datos-2027-1`) y
   subir allí el parquet. Así el repositorio de código sigue sin datos.
2. Crear un *fine-grained personal access token* con acceso únicamente a ese repositorio,
   permiso *Contents: Read-only* y fecha de vencimiento al cierre de la convocatoria.
3. En la app: *Settings → Secrets*:

   ```toml
   password = "..."
   datos_url = "https://api.github.com/repos/<organizacion>/pqrs-datos-2027-1/contents/Resultados_Linea_pregrado_2027-1.parquet"
   datos_token = "github_pat_..."
   ```
4. Guardar y reiniciar la app (*Reboot app*). Compartirla solo con los correos autorizados
   (*Share → Invite viewers*).

Sirve igual cualquier almacenamiento privado que entregue el archivo por URL (S3 o Azure con URL
firmada, por ejemplo; en ese caso no hace falta `datos_token`). La API de contenidos de GitHub
admite archivos de hasta 100 MB.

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
