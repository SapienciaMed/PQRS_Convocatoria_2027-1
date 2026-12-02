# Carpeta `datos/` (no se versiona)

Aquí se colocan **localmente** los archivos con datos personales de los aspirantes:

| Archivo | Uso |
|---|---|
| `Resultados_Linea_pregrado_2027-1.xlsx` (o `Resultados_Lina_Pregrado_2027-1.xlsx`) | Excel de resultados entregado por el área responsable. Entrada de `scripts/generar_parquet.py`. |
| `Resultados_Linea_pregrado_2027-1.parquet` | Base que lee la app. Se genera con `python scripts/generar_parquet.py`. |

**Nunca** suba estos archivos a GitHub: contienen datos personales y sensibles (Ley 1581 de 2012).
El `.gitignore` excluye todo lo que hay en esta carpeta, excepto este README, y el flujo de CI
falla si algún `.parquet`, `.xlsx`, `.xls` o `.csv` llega al repositorio.

Para entregar el parquet al servidor de despliegue use un canal seguro (por ejemplo, una carpeta
institucional con acceso restringido), nunca un commit, un correo abierto ni un enlace público.
