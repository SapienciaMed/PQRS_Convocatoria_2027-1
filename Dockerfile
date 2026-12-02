FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# curl solo se usa para el HEALTHCHECK (no se necesitan compiladores: todas las dependencias traen wheels)
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# Dependencias primero para aprovechar la caché de capas
COPY requirements.txt .
RUN pip install -r requirements.txt

# Código y plantillas (.dockerignore excluye datos, pruebas y archivos locales)
COPY . .

# Ejecutar sin privilegios de root
RUN useradd --create-home appuser
USER appuser

# La base de resultados NO va en la imagen: se monta desde Cloud Storage y se indica con
# PQRS_RUTA_RESULTADOS (ver README, sección "Google Cloud Run").
EXPOSE 8501

HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health || exit 1

ENTRYPOINT ["streamlit", "run", "pqrs.py", "--server.port=8501", "--server.address=0.0.0.0"]
