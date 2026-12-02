import re
from datetime import date

import docx
import pandas as pd
import pytest

import pqrs_core as core
from conftest import ArchivoSubido, png


def texto_docx(buffer) -> str:
    d = docx.Document(buffer)
    partes = [p.text for p in d.paragraphs]
    for t in d.tables:
        for fila in t.rows:
            for celda in fila.cells:
                partes += [p.text for p in celda.paragraphs]
    return "\n".join(partes)


def test_todas_las_plantillas_existen():
    for nombre in core.PLANTILLAS.values():
        assert (core.DIR_PLANTILLAS / nombre).is_file(), nombre


@pytest.mark.parametrize("tipo", core.TIPOS_DOCUMENTO)
def test_genera_todos_los_tipos_sin_marcadores(tipo, df_sintetico):
    row = core.preparar_datos(df_sintetico).iloc[0]
    for con_imagenes in (False, True):
        i1 = ArchivoSubido(png()) if con_imagenes else None
        i2 = ArchivoSubido(png((0, 0, 200))) if con_imagenes else None
        buffer = core.generar_documento(tipo, row, "2027-TEST-1", date(2026, 12, 1), i1, i2)
        texto = texto_docx(buffer)
        assert not re.search(r"\{\{|\{%|<NA>|\bnan\b", texto)
        assert "2027-TEST-1" in texto
        assert "1 de diciembre de 2026" in texto
        assert "ASPIRANTE DE PRUEBA" in texto


@pytest.mark.parametrize("tipo", core.TIPOS_DOCUMENTO)
def test_inserta_imagenes(tipo, df_sintetico):
    row = core.preparar_datos(df_sintetico).iloc[0]
    sin = docx.Document(core.generar_documento(tipo, row, "R", date(2026, 12, 1)))
    con = docx.Document(core.generar_documento(tipo, row, "R", date(2026, 12, 1),
                                               ArchivoSubido(png()), ArchivoSubido(png())))
    esperadas = 2 if tipo in core.TIPOS_CON_DOS_IMAGENES else 1
    assert len(con.inline_shapes) - len(sin.inline_shapes) == esperadas


def test_punto_de_corte_en_letras(df_sintetico):
    row = core.preparar_datos(df_sintetico).iloc[0]
    texto = texto_docx(core.generar_documento(core.TIPO_PUNTO_CORTE, row, "R", date(2026, 12, 1)))
    assert "CIENTO DIECISIETE (117) PUNTOS por la fuente de financiación de Presupuesto Participativo" in texto
    assert "CIENTO TREINTA Y TRES (133) PUNTOS por la fuente de financiación de Recurso Ordinario" in texto
    assert "OCHENTA Y CUATRO (84) PUNTOS" in texto


def test_falla_si_falta_una_variable_de_la_plantilla(df_sintetico):
    row = core.preparar_datos(df_sintetico.drop(columns=["cal_m"])).iloc[0]
    with pytest.raises(ValueError, match="cal_m"):
        core.generar_documento(core.TIPO_PUNTO_CORTE, row, "R", date(2026, 12, 1))


def test_preparar_datos_valida_columnas(df_sintetico):
    with pytest.raises(ValueError, match="Nombre"):
        core.preparar_datos(df_sintetico.drop(columns=["Nombre"]))


def test_formato_numero():
    assert core.formato_numero("72") == "SETENTA Y DOS (72)"
    assert core.formato_numero(7.5) == "SIETE COMA CINCO (7,5)"
    assert core.formato_numero("NO APLICA") == "NO APLICA"
    assert core.formato_numero(pd.NA) == ""
    assert core.formato_numero("") == ""


def test_fechas_y_textos():
    assert core.fecha_larga(date(2026, 12, 1)) == "1 de diciembre de 2026"
    assert core.fecha_corta(date(2026, 12, 1)) == "01/12/2026"
    assert core.normalizar_documento(" 1.234.567,89 ") == "123456789"
    assert core.sanear_nombre_archivo('A/B\\C:D*E?F"G<H>I|J.docx') == "ABCDEFGHIJ.docx"
