"""Pruebas de la interfaz con streamlit.testing (sin navegador) y datos sintéticos."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "pqrs.py")


@pytest.fixture
def app(monkeypatch, parquet_sintetico):
    monkeypatch.setenv("PQRS_RUTA_RESULTADOS", str(parquet_sintetico))
    monkeypatch.delenv("PQRS_PASSWORD", raising=False)
    return AppTest.from_file(APP, default_timeout=60)


def test_flujo_completo(app):
    at = app.run()
    assert not at.exception
    assert any("1 registros" in s.value for s in at.success)

    at.text_input[0].input(" 1.234.567.890 ").run()  # búsqueda con puntos y espacios
    assert any("Aspirante encontrado" in s.value for s in at.success)

    at.button[0].click().run()
    assert any("radicado" in e.value for e in at.error)  # radicado obligatorio

    at.text_input(key="radicado").input("2027-TEST-1").run()
    at.button[0].click().run()
    assert not at.exception
    assert len(at.get("download_button")) == 1
    assert any("Fecha de generación" in i.value for i in at.info)

    at.run()  # la descarga sobrevive al re-run
    assert len(at.get("download_button")) == 1

    at.selectbox(key="tipo_documento").select("IMPEDIDO ART. 71 LITERAL A").run()
    assert len(at.get("download_button")) == 0


def test_sin_archivo_pide_cargarlo(monkeypatch, tmp_path):
    monkeypatch.setenv("PQRS_RUTA_RESULTADOS", str(tmp_path / "no_existe.parquet"))
    monkeypatch.delenv("PQRS_PASSWORD", raising=False)
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert any("Cárguelo" in w.value for w in at.warning)


def test_contrasena(monkeypatch, parquet_sintetico):
    monkeypatch.setenv("PQRS_RUTA_RESULTADOS", str(parquet_sintetico))
    monkeypatch.setenv("PQRS_PASSWORD", "clave-de-prueba")
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.success  # no muestra datos sin contraseña
    at.text_input(key="clave_acceso").input("incorrecta").run()
    assert any("incorrecta" in e.value for e in at.error)
    at.text_input(key="clave_acceso").input("clave-de-prueba").run()
    assert any("1 registros" in s.value for s in at.success)
