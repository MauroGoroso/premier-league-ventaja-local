"""Funciones para descargar, limpiar y transformar los datos de la Premier League."""
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
RAW = RAIZ / "data" / "raw"
PROCESSED = RAIZ / "data" / "processed"

TEMPORADAS = ["1516", "1617", "1718", "1819", "1920", "2021", "2122", "2223", "2324", "2425"]
COLUMNAS = ["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG", "FTR", "HS", "AS", "HST", "AST"]
URL = "https://football-data.co.uk/mmz4281/{t}/E0.csv"


def descargar_temporadas(temporadas=TEMPORADAS):
    """Descarga los CSV que todavía no estén en data/raw."""
    RAW.mkdir(parents=True, exist_ok=True)
    for t in temporadas:
        destino = RAW / f"E0_{t}.csv"
        if destino.exists():
            continue
        pd.read_csv(URL.format(t=t)).to_csv(destino, index=False)
        print(f"Descargada {t}")


def nombre_temporada(t):
    """'1516' -> '2015/16'"""
    return f"20{t[:2]}/{t[2:]}"


def cargar_partidos(temporadas=TEMPORADAS):
    """Une las temporadas en un DataFrame limpio, una fila por partido."""
    lista = []
    for t in temporadas:
        df_t = pd.read_csv(RAW / f"E0_{t}.csv", usecols=COLUMNAS)
        df_t["Temporada"] = nombre_temporada(t)
        lista.append(df_t)
    partidos = pd.concat(lista, ignore_index=True)
    partidos = partidos.dropna(subset=["HomeTeam", "FTHG"])
    partidos["Date"] = pd.to_datetime(partidos["Date"], dayfirst=True, format="mixed")
    partidos["TotalGoles"] = partidos["FTHG"] + partidos["FTAG"]
    return partidos


def formato_largo(partidos):
    """Una fila por equipo y partido, con goles a favor, en contra y condición."""
    local = partidos[["Temporada", "Date", "HomeTeam", "FTHG", "FTAG"]].rename(
        columns={"HomeTeam": "Equipo", "FTHG": "GF", "FTAG": "GC"})
    local["Condicion"] = "Local"
    visita = partidos[["Temporada", "Date", "AwayTeam", "FTAG", "FTHG"]].rename(
        columns={"AwayTeam": "Equipo", "FTAG": "GF", "FTHG": "GC"})
    visita["Condicion"] = "Visitante"
    return pd.concat([local, visita], ignore_index=True)


def tabla_posiciones(partidos, temporada):
    """Tabla de posiciones de una temporada (ej. '2024/25'),
    ordenada por puntos, diferencia de gol y goles a favor."""
    # Una fila por equipo y partido, solo de esa temporada
    df = partidos[partidos["Temporada"] == temporada]
    largo = formato_largo(df)

    # Ganó, empató o perdió (True/False -> 1/0, para poder sumar)
    largo["G"] = (largo["GF"] > largo["GC"]).astype(int)
    largo["E"] = (largo["GF"] == largo["GC"]).astype(int)
    largo["P"] = (largo["GF"] < largo["GC"]).astype(int)

    tabla = largo.groupby("Equipo").agg(
        PJ=("GF", "size"),
        G=("G", "sum"),
        E=("E", "sum"),
        P=("P", "sum"),
        GF=("GF", "sum"),
        GC=("GC", "sum"),
    ).reset_index()

    tabla["DG"] = tabla["GF"] - tabla["GC"]
    tabla["Pts"] = tabla["G"] * 3 + tabla["E"]

    # Desempate: puntos, después diferencia de gol, después goles a favor
    tabla = tabla.sort_values(["Pts", "DG", "GF"], ascending=False)

    # El índice como posición: 1, 2, 3...
    tabla = tabla.reset_index(drop=True)
    tabla.index = tabla.index + 1
    tabla.index.name = "Pos"
    return tabla


