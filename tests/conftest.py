"""Datos sintéticos para las pruebas: nunca se usan datos reales de aspirantes."""
import json
import struct
import sys
import zlib
from pathlib import Path

import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

ESQUEMA = RAIZ / "scripts" / "esquema_2026-2.json"

# Valores de ejemplo (ficticios) para las columnas que leen las plantillas
VALORES = {
    "id_usuario": 1, "periodo": 17, "Documento": 1234567890,
    "Nombre": "ASPIRANTE DE PRUEBA", "Correo": "prueba@example.com",
    "Celular": "3000000000", "CelularAlterno": "3000000001",
    "fuente_pp": "Si", "fuente_ro": "Si",
    "fuente_escogida": "Presupuesto Participativo y Recurso Ordinario",
    "fuente_no_paso": "Presupuesto Participativo y Recurso Ordinario",
    "Comuna": "1 - POPULAR", "Estrato_pp": "Estrato 2", "Estrato_ro": "Estrato 2",
    "Estrato_unificado": "Estrato 2", "tipo_estrato": "estratos 1, 2 y 3",
    "punto_corte_pp": "117", "punto_corte_ro": "133",
    "no_alcanza_ptc": "usted no alcanzó el punto de corte para la Comuna 1 - POPULAR y para la fuente "
                      "de financiación de Recurso Ordinario, estratos 1, 2 y 3",
    "comentario_ptc": "117 puntos por la fuente de financiación de Presupuesto Participativo y 133 "
                      "por la fuente de financiación de Recurso Ordinario",
    "cal_b_Cal_c": "20", "cal_d": "15", "cal_e": "9", "cal_f": "10", "cal_g": "10", "cal_h": "5",
    "cal_i": "15", "cal_j": "0", "cal_k": "0", "cal_l": "0", "cal_m": "0", "cal_total": "84",
    "IES": "INSTITUCIÓN DE PRUEBA", "PROGRAMA": "PROGRAMA DE PRUEBA - PRESENCIAL - SNIES: 1 (MEDELLIN)",
    "Observaciones Presupuesto Participativo": "Cumple con todos los habilitantes",
    "Observaciones Recurso Ordinario": "Cumple con todos los habilitantes",
}


def png(color=(200, 0, 0), lado=20) -> bytes:
    """PNG sintético mínimo."""
    crudo = b"".join(b"\x00" + bytes(color) * lado for _ in range(lado))
    bloque = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + bloque(b"IHDR", struct.pack(">IIBBBBB", lado, lado, 8, 2, 0, 0, 0))
            + bloque(b"IDAT", zlib.compress(crudo)) + bloque(b"IEND", b""))


class ArchivoSubido:
    """Imita el UploadedFile de Streamlit (solo .getvalue())."""

    def __init__(self, contenido: bytes):
        self._contenido = contenido

    def getvalue(self):
        return self._contenido


@pytest.fixture
def df_sintetico() -> pd.DataFrame:
    columnas = [c["nombre"] for c in json.loads(ESQUEMA.read_text(encoding="utf-8"))["columnas"]]
    columnas += ["cal_m", "comentario_ediles"]
    fila = {c: VALORES.get(c, f"valor {c}") for c in columnas}
    return pd.DataFrame([fila])


@pytest.fixture
def parquet_sintetico(tmp_path, df_sintetico) -> Path:
    ruta = tmp_path / "resultados_sinteticos.parquet"
    df_sintetico.to_parquet(ruta, index=False)
    return ruta
