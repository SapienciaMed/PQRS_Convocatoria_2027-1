"""TEMPORAL: cifra datos/<ARCHIVO_RESULTADOS> en datos/<ARCHIVO_CIFRADO> para incluirlo en el repositorio.

Uso:  python scripts/cifrar_parquet.py

La llave está en pqrs_core.CLAVE_CIFRADO_TEMPORAL, así que esto NO protege la base frente a quien
tenga acceso al repositorio. Retirar junto con el archivo .enc cuando la base se monte desde
Cloud Storage (ver README).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402
from io import BytesIO  # noqa: E402

from pqrs_core import DIR_DATOS, ARCHIVO_RESULTADOS, cifrar_parquet, descifrar_parquet, ruta_cifrado  # noqa: E402

origen = DIR_DATOS / ARCHIVO_RESULTADOS
destino = ruta_cifrado()
contenido = origen.read_bytes()
destino.write_bytes(cifrar_parquet(contenido))

# Verificación: el archivo cifrado se descifra igual al original
assert descifrar_parquet(destino.read_bytes()) == contenido
filas = len(pd.read_parquet(BytesIO(contenido)))
print(f"Cifrado {origen.name} -> {destino.name}: {filas} filas, {destino.stat().st_size:,} bytes")
