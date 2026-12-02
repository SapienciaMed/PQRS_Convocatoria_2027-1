"""Genera Resultados_Linea_pregrado_2027-1.parquet con la misma estructura que el de 2026-2
(mismas 90 columnas, orden y tipos) más las columnas nuevas de 2027-1 al final.

Uso (desde la raíz del repositorio):
    python scripts/generar_parquet.py [ruta_excel_2027-1]

Por defecto busca el Excel en datos/ y guarda el parquet en datos/ (carpeta excluida de git).
La estructura de referencia de 2026-2 (columnas, orden, tipos y nulos permitidos, sin datos)
está en scripts/esquema_2026-2.json. No imprime datos personales: solo conteos.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

BASE = Path(__file__).parent
DATOS = BASE.parent / "datos"
ESQUEMA = BASE / "esquema_2026-2.json"
SALIDA = DATOS / "Resultados_Linea_pregrado_2027-1.parquet"
CANDIDATOS_EXCEL = [
    DATOS / "Resultados_Linea_pregrado_2027-1.xlsx",
    DATOS / "Resultados_Lina_Pregrado_2027-1.xlsx",
]


def cargar_esquema():
    """Columnas de 2026-2 en orden: nombre -> (tipo Arrow, admite nulos)."""
    cols = json.loads(ESQUEMA.read_text(encoding="utf-8"))["columnas"]
    return {c["nombre"]: (c["tipo"], c["admite_nulos"]) for c in cols}

FI = "FORMULARIO INCOMPLETO"
NA_TXT = "NO APLICA"
PP = "Presupuesto Participativo"
RO = "Recurso Ordinario"
AMBAS = f"{PP} y {RO}"
COLUMNAS_ENTERAS = ["id_usuario", "periodo", "Documento"]
# Columnas nuevas de 2027-1 (al final, después de las 90 de 2026-2), requeridas por la
# plantilla de punto de corte del jurídico: l) Bonificación ediles y m) Bonificación.
# En el Excel: cal_l = Edil JAL con elección vigente (15 pts); cal_M = bonificación (10 pts).
COLUMNAS_NUEVAS = {"cal_m": "cal_M", "comentario_ediles": None}

# Columna 2026-2 -> columna equivalente en el Excel 2027-1 (formulario crudo).
RENOMBRES = {
    "fuente_ro": "_1_FF_RecursoOrdinario",
    "fuente_pp": "_1_FF_RecursoPresupuestoParticipativo",
    "TipoDocumento": "_2_TipoDocumento",
    "Documento": "_3_NúmeroDocumento",
    "Comuna": "_22_ComunaOCorregimientoResidencia",
    "Estrato_ro": "_29_EstratoViviendaDondeReside",
    "Estrato_pp": "_29a_EstratoViviendaDondeReside_PP",
    "Telefono": "_31_TeléfonoFijo",
    "Celular": "_32_Celular",
    "CelularAlterno": "_33_CelularAlterno",
    "Correo": "_34_CorreoElectrónico",
    "ConfirmarCorreoElectrónico": "_35_ConfirmarCorreoElectrónico",
    "Estado_Formulario": "Estado_Formulario_Fase_1",
    "punto_corte_pp": "PUNTO CORTE PP",
    "punto_corte_ro": "PUNTO CORTE RO",
    "cal_b_Cal_c": "cal_b_o_c",
    "Sexo": "_7_SexoBiológico",
    "OrientacionSexual": "_72_OrientaciónSexual",
    "IdentidadGenero": "_73_IdentidadGénero",
    "DepNacimineto": "_17_DepartamentoNacimiento",
    "MunNacimiento": "_18_MunicipioNacimiento",
    "DepResidencia": "_19_DepartamentoResidencia",
    "MunResidencia": "_20_MunicipioResidencia",
    "TiempoDistrito": "_21_TiempoResidenciaDistrito",
    "TiempoComuna": "_23_TiempoResidenciaComunaCorregimiento",
    "Barrio": "_24_BarrioResidencia",
    "Direccion": "_25_DirecciónResidencia",
    "Sisben": "_30_PuntajeSisbén",
    "icfes": "_101_PuestoPuntajePercentilPruebasICFESSaber",
    "semestre_cursar": "_133_SemestreAcadémicoCursaráPeríodo",
    "promedio": "_135_PromedioAcumuladoProgramaAcadémicoEstudiando",
}
# IES / programa: el formulario 2027-1 los reparte en dos preguntas excluyentes
# (_130/_131 general y _125/_126 Matrícula Cero); se toma la primera no vacía.
COALESCE = {
    "IES": ["_130_IES_AspiraIngresarEstaEstudiando", "_125_IES_PúblicaAdelantaFormaciónProfesionalMatrículaCero"],
    "PROGRAMA": ["_131_ProgramaAcadémicoCursarOCursando_IES", "_126_NombrePregradoEstudiandoMatrículaCero"],
}

# Convención 2026-2 para formularios incompletos (verificada: 1.422/1.422 filas).
COLS_NO_APLICA_SI_INCOMPLETO = [
    "hab_a", "hab_b", "hab_c_pp", "hab_c_ro", "hab_abc", "hab_ac", "hab_d", "hab_e", "hab_f",
    "habilitado_pp", "habilitado_ro", "imp_a", "imp_b_pp", "imp_b_ro", "imp_c", "impedido_pp",
    "impedido_ro", "admitido_pp", "admitido_ro", "cal_b_Cal_c", "cal_d", "cal_e", "cal_f", "cal_g",
    "cal_h", "cal_i", "cal_j", "cal_k", "cal_l", "cal_m", "cal_total",
]
COLS_FI_SI_INCOMPLETO = [
    "Observaciones Presupuesto Participativo", "RESULTADO CONVOCATORIA PP",
    "Observaciones Recurso Ordinario", "RESULTADO CONVOCATORIA RO",
    "_136_ModalidadCréditoRecursosPP", "_137_ModalidadCréditoCondonableRecursosOrdinarios",
    "Sexo", "OrientacionSexual", "IdentidadGenero", "DepNacimineto", "MunNacimiento", "DepResidencia",
    "MunResidencia", "TiempoDistrito", "TiempoComuna", "Barrio", "Direccion", "Sisben", "IES_AC",
    "PROG_AC", "MOD_PROG", "icfes", "semestre_cursar",
    "_134_CuentaPromedioAcumuladoDosPrimerosSemestres", "promedio", "TIPO_ESTABLECIMIENTO",
]
COLS_FI_SI_VACIO_E_INCOMPLETO = ["IES", "PROGRAMA"]  # en 2026-2 conservan el valor si existe


def a_texto(s: pd.Series) -> pd.Series:
    """Convierte a string sin '.0' en enteros y conservando nulos."""
    def conv(v):
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return pd.NA
        if isinstance(v, float) and v.is_integer():
            return str(int(v))
        return str(v).strip()
    return s.map(conv).astype("string")


def derivar(d: pd.DataFrame) -> dict:
    """Reglas derivadas de 2026-2 (cada una reproduce el 2026-2 en >= 99,99 % de filas)."""
    idx = d.index
    inc = d["Estado_Formulario"].eq("incompleto").fillna(False).to_numpy(bool)
    fp = d["fuente_pp"].eq("Si").fillna(False).to_numpy(bool)
    fr = d["fuente_ro"].eq("Si").fillna(False).to_numpy(bool)
    out = {}
    out["fuente_escogida"] = pd.Series(np.where(fp & ~fr, PP, np.where(fr & ~fp, RO, AMBAS)), index=idx)
    out["Estrato_unificado"] = d["Estrato_pp"].fillna(d["Estrato_ro"])
    eu_alto = out["Estrato_unificado"].isin(["Estrato 4", "Estrato 5", "Estrato 6"]).fillna(False).to_numpy(bool)
    solo_ro = out["fuente_escogida"].eq(RO).to_numpy(bool)
    te = np.where(solo_ro, "estratos 1, 2, 3 y 4", np.where(eu_alto, "estratos 4, 5 y 6", "estratos 1, 2 y 3"))
    out["tipo_estrato"] = pd.Series(np.where(inc, FI, te), index=idx)

    rpp = d["RESULTADO CONVOCATORIA PP"].eq("NO PRESELECCIONADO").fillna(False).to_numpy(bool)
    rro = d["RESULTADO CONVOCATORIA RO"].eq("NO PRESELECCIONADO").fillna(False).to_numpy(bool)
    pres_pp = d["RESULTADO CONVOCATORIA PP"].eq("PRESELECCIONADO").fillna(False).to_numpy(bool)
    fnp = pd.Series(np.where(rpp & rro, AMBAS, np.where(rpp, PP, np.where(rro, RO, None))), index=idx, dtype="string")
    out["fuente_no_paso"] = fnp

    tes, com = out["tipo_estrato"].astype("string"), d["Comuna"]
    pcp, pcr = d["punto_corte_pp"], d["punto_corte_ro"]
    nap = pd.Series(pd.NA, index=idx, dtype="string")
    cpt = pd.Series(pd.NA, index=idx, dtype="string")
    m = fnp.eq(AMBAS).fillna(False).to_numpy(bool)
    nap[m] = ("usted no alcanzó el punto de corte para la Comuna " + com[m]
              + " y para la fuente de financiación de Recurso Ordinario, " + tes[m])
    cpt[m] = (pcp[m] + " puntos por la fuente de financiación de Presupuesto Participativo y "
              + pcr[m] + " por la fuente de financiación de Recurso Ordinario")
    m = fnp.eq(PP).fillna(False).to_numpy(bool)
    nap[m] = "usted no alcanzó el punto de corte para la Comuna " + com[m] + ", " + tes[m]
    cpt[m] = pcp[m] + " puntos"
    m_ro = fnp.eq(RO).fillna(False).to_numpy(bool)
    m = m_ro & solo_ro
    nap[m] = "usted no alcanzó el punto de corte para la fuente de financiación de Recurso Ordinario, " + tes[m]
    cpt[m] = pcr[m] + " puntos"
    m = m_ro & ~solo_ro & pres_pp
    nap[m] = "usted no alcanzó el puntaje de corte"
    cpt[m] = pcr[m] + " puntos"
    out["no_alcanza_ptc"], out["comentario_ptc"] = nap, cpt

    prom = d["promedio"]
    out["comentario_bc"] = pd.Series(np.where(inc, FI, np.where(
        prom.notna().to_numpy(bool),
        "Indique el promedio acumulado del programa académico que está estudiando:",
        "Puesto, puntaje o percentil en las pruebas (ICFES) o (SABER11): ")), index=idx)
    out["icfes_promedio"] = pd.Series(np.where(inc, FI, prom.fillna(d["icfes"])), index=idx)
    out["comentario_d"] = pd.Series(np.where(inc, FI, d["MOD_PROG"].map({
        "UNIVERSITARIA": "Universitario", "TECNOLOGICA": "Técnologico",
        "FORMACION TECNICA PROFESIONAL": "FORMACION TECNICA PROFESIONAL"})), index=idx)
    oficial = d["TIPO_ESTABLECIMIENTO"].isin(["OFICIAL", "COBERTURA CONTRATADA"]).fillna(False).to_numpy(bool)
    out["inst_egresa"] = pd.Series(np.where(inc, FI, np.where(
        oficial, "Institución educativa oficial o por cobertura del Distrito de Medellín.",
        "institución educativa privada o ubicada por fuera del Distrito de Medellín.")), index=idx)
    for col, cal, palabra in [("comentario_vulnerabilidad", "cal_j", "vulnerabilidad"),
                              ("comentario_discapacidad", "cal_k", "discapacidad"),
                              ("comentario_bonificacion", "cal_m", "bonificación")]:
        v = pd.to_numeric(d[cal], errors="coerce").astype(float).fillna(0).to_numpy()
        out[col] = pd.Series(np.where(inc, FI, np.where(
            v > 0, f"presenta alguna condición de {palabra}", f"no presenta alguna condición de {palabra}")), index=idx)
    v = pd.to_numeric(d["cal_l"], errors="coerce").astype(float).fillna(0).to_numpy()
    out["comentario_ediles"] = pd.Series(np.where(inc, FI, np.where(
        v > 0, "es edil de una Junta Administradora Local con elección vigente",
        "no es edil con elección vigente")), index=idx)
    return {k: v.astype("string") for k, v in out.items()}


def main():
    excel = Path(sys.argv[1]) if len(sys.argv) > 1 else next((p for p in CANDIDATOS_EXCEL if p.exists()), None)
    if excel is None or not excel.exists():
        sys.exit("No se encontró el Excel de resultados 2027-1.")
    esquema_ref = cargar_esquema()
    columnas_ref = list(esquema_ref)
    x = pd.read_excel(excel, dtype=object)
    print(f"Excel: {x.shape[0]} filas, {x.shape[1]} columnas | referencia: {len(columnas_ref)} columnas")

    # 1) Construir columnas con nombres 2026-2 (todo como texto; enteros al final).
    d = pd.DataFrame(index=x.index)
    for col in columnas_ref:
        if col in RENOMBRES:
            d[col] = a_texto(x[RENOMBRES[col]])
        elif col in COALESCE:
            a, b = (a_texto(x[c]) for c in COALESCE[col])
            d[col] = a.fillna(b)
        elif col in x.columns:
            d[col] = a_texto(x[col])
    for col, origen in COLUMNAS_NUEVAS.items():
        if origen:
            d[col] = a_texto(x[origen])

    # 2a) En 2027-1 la acreditación viene como 0/1; 2026-2 usa la frase que lee la plantilla.
    #     Equivalencia verificada con cal_f (100 % de filas completas en ambos años).
    d["IES_AC"] = d["IES_AC"].replace({"1": "se encuentra acreditada en alta calidad",
                                       "0": "no se encuentra acreditada en alta calidad"})
    d["PROG_AC"] = d["PROG_AC"].replace({"1": "se encuentra acreditado en alta calidad",
                                         "0": "no se encuentra acreditado en alta calidad"})

    # 2b) Normalizar marcadores de formulario incompleto ("Formulario incompleto" -> mayúsculas).
    for col in ["Observaciones Presupuesto Participativo", "Observaciones Recurso Ordinario"]:
        d[col] = d[col].replace({"Formulario incompleto": FI})
    inc = d["Estado_Formulario"].eq("incompleto").fillna(False)
    for col in COLS_NO_APLICA_SI_INCOMPLETO:
        d.loc[inc, col] = NA_TXT
    for col in COLS_FI_SI_INCOMPLETO:
        d.loc[inc, col] = FI
    for col in COLS_FI_SI_VACIO_E_INCOMPLETO:
        d.loc[inc & d[col].isna(), col] = FI
    # Formularios incompletos sin fuente marcada (2 filas en 2027-1): en 2026-2 la
    # columna nunca es nula y el caso "No/No" existe, así que se codifica como "No".
    for col in ["fuente_pp", "fuente_ro"]:
        d.loc[inc & d[col].isna(), col] = "No"

    # 3) Columnas derivadas (reglas verificadas contra 2026-2).
    for col, serie in derivar(d).items():
        d[col] = serie

    columnas = columnas_ref + list(COLUMNAS_NUEVAS)
    faltantes = [c for c in columnas if c not in d.columns]
    if faltantes:
        sys.exit(f"Columnas sin equivalente: {faltantes}")
    d = d[columnas]

    # 4) Documento único: si hay duplicados se conserva el último registro en el
    #    orden en que aparece en el Excel de resultados (decisión confirmada).
    n_antes = len(d)
    dup = d["Documento"].duplicated(keep=False)
    d = d.drop_duplicates("Documento", keep="last")
    print(f"Filas eliminadas por Documento duplicado: {n_antes - len(d)} "
          f"(estado del registro conservado: {d.loc[dup.reindex(d.index), 'Estado_Formulario'].value_counts().to_dict()})")

    # 5) dtypes de la referencia.
    for col, (tipo, _) in esquema_ref.items():
        if tipo == "int64":
            d[col] = pd.to_numeric(d[col], errors="raise").astype("int64")
        else:
            d[col] = d[col].astype("string")
    for col in COLUMNAS_NUEVAS:
        d[col] = d[col].astype("string")
    d = d.reset_index(drop=True)

    # 6) Validaciones.
    assert list(d.columns) == columnas, "Columnas u orden distintos"
    assert all(str(d[c].dtype) == ("int64" if t == "int64" else "string") for c, (t, _) in esquema_ref.items()), "dtypes distintos"
    assert d["Documento"].is_unique, "Documento no es único"
    for col in COLUMNAS_NUEVAS:
        if d[col].isna().any():
            raise AssertionError(f"Nulos en la columna nueva {col}")
    for col, (_, admite_nulos) in esquema_ref.items():
        if not admite_nulos and d[col].isna().any():
            raise AssertionError(f"Nulos en {col}, que en 2026-2 no tiene nulos")
    # Mismo esquema Arrow que 2026-2 (pandas 3 escribiría large_string en lugar de string).
    esquema = pa.schema([pa.field(c, pa.int64() if t == "int64" else pa.string()) for c, (t, _) in esquema_ref.items()]
                        + [pa.field(c, pa.string()) for c in COLUMNAS_NUEVAS])
    tabla = pa.Table.from_pandas(d, schema=esquema, preserve_index=False)
    pq.write_table(tabla, SALIDA)
    assert pq.read_schema(SALIDA).remove_metadata().equals(esquema), "Esquema Arrow distinto"
    print(f"Guardado datos/{SALIDA.name}: {d.shape}")


if __name__ == "__main__":
    main()
