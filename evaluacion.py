"""Evalúa el asistente: pasa cada pregunta de casos_evaluacion.py por el motor de llm_sql.py,
compara el resultado con el de la consulta correcta y guarda el registro en resultados.csv.

Uso:  python evaluacion.py
"""
import sqlite3
import time
from pathlib import Path

import pandas as pd
from google.genai import errors as genai_errors

from casos_evaluacion import CASOS
from llm_sql import ejecutar_sql, generar_y_ejecutar, obtener_esquema

ARCHIVO_RESULTADOS = Path(__file__).parent / "resultados.csv"
# Segundos de pausa entre preguntas, para no chocar con los límites de uso de la API
PAUSA_ENTRE_CASOS = 4


def _normalizar(valor):
    """Convierte un valor a texto comparable (3.0 y 3 son lo mismo; los decimales se redondean)."""
    if pd.isna(valor):
        return "NULL"
    if hasattr(valor, "item"):  # tipos de numpy -> tipos normales de Python
        valor = valor.item()
    if isinstance(valor, float):
        valor = round(valor, 2)
        if valor.is_integer():
            valor = int(valor)
    return str(valor)


def _filas(df, ordenado):
    # Dentro de cada fila se ordenan los valores: así no importa el orden de las columnas
    filas = [
        tuple(sorted(_normalizar(v) for v in fila))
        for fila in df.itertuples(index=False, name=None)
    ]
    # El orden de las filas solo importa si el caso lo pide
    return filas if ordenado else sorted(filas)


def mismos_resultados(esperado, obtenido, ordenado=False):
    """Compara dos tablas por su contenido. Devuelve (coinciden, motivo_si_no).

    Se ignoran los nombres de columna (alias distintos no son un error) y el orden de
    las columnas. Se exige el mismo número de filas y columnas y los mismos valores.
    """
    if esperado.shape != obtenido.shape:
        return False, (
            f"forma distinta: esperado {esperado.shape[0]} filas x {esperado.shape[1]} columnas, "
            f"obtenido {obtenido.shape[0]} x {obtenido.shape[1]}"
        )
    if _filas(esperado, ordenado) != _filas(obtenido, ordenado):
        return False, "los valores no coinciden con la referencia"
    return True, ""


def evaluar_caso(caso, esquema):
    registro = {
        "id": caso["id"],
        "tipo": caso.get("tipo", ""),
        "pregunta": caso["pregunta"],
        "estado": "",
        "intentos": None,
        "sql_modelo": "",
        "sql_correcto": " ".join(caso["sql_correcto"].split()),
        "detalle": "",
    }

    # 1. Resultado esperado, con tu consulta de referencia
    try:
        esperado = ejecutar_sql(caso["sql_correcto"])
    except (sqlite3.Error, pd.errors.DatabaseError) as e:
        registro["estado"] = "referencia_invalida"
        registro["detalle"] = f"Tu sql_correcto falla: {e}"
        return registro

    # 2. Resultado del modelo
    try:
        sql, obtenido, intentos = generar_y_ejecutar(caso["pregunta"], esquema)
    except ValueError as e:
        registro["estado"] = "rechazada"
        registro["detalle"] = str(e)
        return registro
    except (sqlite3.Error, pd.errors.DatabaseError) as e:
        registro["estado"] = "error_sql"
        registro["detalle"] = f"Sin consulta válida tras los intentos: {e}"
        return registro
    except genai_errors.APIError as e:
        registro["estado"] = "error_api"
        registro["detalle"] = str(e)
        return registro

    registro["sql_modelo"] = " ".join(sql.split())
    registro["intentos"] = intentos

    # 3. Comparación
    coinciden, motivo = mismos_resultados(esperado, obtenido, caso.get("ordenado", False))
    registro["estado"] = "acierto" if coinciden else "fallo"
    registro["detalle"] = motivo
    return registro


def mostrar_resumen(registros):
    df = pd.DataFrame(registros)

    # Los errores de la API y las referencias inválidas no dicen nada sobre el modelo
    no_evaluables = df["estado"].isin(["error_api", "referencia_invalida"])
    validos = df[~no_evaluables]

    print("\n" + "=" * 60)
    print("RESUMEN")
    print("=" * 60)

    if validos.empty:
        print("No hay ningún caso evaluable.")
    else:
        aciertos = (validos["estado"] == "acierto").sum()
        print(f"Casos evaluados: {len(validos)}")
        print(f"Aciertos: {aciertos} ({100 * aciertos / len(validos):.1f} %)")

        con_correccion = validos[(validos["estado"] == "acierto") & (validos["intentos"] > 1)]
        print(f"  de ellos, tras corregir un error de SQL: {len(con_correccion)}")

        print("\nPor tipo de pregunta:")
        por_tipo = validos.groupby("tipo")["estado"].agg(
            total="count", aciertos=lambda s: (s == "acierto").sum()
        )
        por_tipo["porcentaje"] = (100 * por_tipo["aciertos"] / por_tipo["total"]).round(1)
        print(por_tipo.to_string())

    print("\nEstados:")
    print(df["estado"].value_counts().to_string())

    if no_evaluables.any():
        print(
            f"\nAtención: {no_evaluables.sum()} caso(s) no cuentan en el porcentaje "
            "(error de la API o referencia inválida). Revisa la columna 'detalle'."
        )


def main():
    esquema = obtener_esquema()
    registros = []

    for i, caso in enumerate(CASOS):
        print(f"\n[{i + 1}/{len(CASOS)}] {caso['pregunta']}")
        registro = evaluar_caso(caso, esquema)
        print(f"  -> {registro['estado']}  {registro['detalle']}")
        registros.append(registro)

        if i < len(CASOS) - 1:
            time.sleep(PAUSA_ENTRE_CASOS)

    # utf-8-sig para que Excel abra bien las tildes
    pd.DataFrame(registros).to_csv(ARCHIVO_RESULTADOS, index=False, encoding="utf-8-sig")
    print(f"\nRegistro guardado en {ARCHIVO_RESULTADOS.name}")

    mostrar_resumen(registros)


if __name__ == "__main__":
    main()