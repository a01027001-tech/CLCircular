"""Servicio de carga, validación y almacenamiento de datos."""
from pathlib import Path
from typing import Optional

import pandas as pd

from app.config import settings
from app.models.schemas import Corridor, Sector


# Columnas esperadas por tipo de dataset (flexibles)
VOLUME_COLS = ["fecha", "volumen", "corredor", "sector", "cliente", "ruta"]
TRANSIT_COLS = ["fecha", "tiempo_transito_horas", "ruta", "origen", "destino"]
TEMP_COLS = ["fecha", "temperatura_c", "ruta", "sensor_id"]
MERMA_COLS = ["fecha", "merma_pct", "sector", "corredor", "volumen"]
INCIDENT_COLS = ["fecha", "tipo_incidente", "ruta", "descripcion"]
ROUTE_COLS = ["ruta", "origen", "destino", "corredor", "km"]
CLIENT_COLS = ["cliente", "sector", "corredor", "volumen_anual"]


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Normaliza nombres de columnas a minúsculas y sin espacios."""
    df = df.copy()
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    return df


def infer_date_column(df: pd.DataFrame) -> Optional[str]:
    """Infiere columna de fecha."""
    for cand in ["fecha", "date", "fecha_entrega", "periodo"]:
        if cand in df.columns:
            return cand
    for c in df.columns:
        if "fecha" in c or "date" in c:
            return c
    return None


def load_uploaded_file(path: Path) -> tuple[pd.DataFrame, str]:
    """
    Carga CSV o Excel. Retorna (DataFrame, mensaje).
    """
    path = Path(path)
    if not path.exists():
        return pd.DataFrame(), "Archivo no encontrado"
    try:
        if path.suffix.lower() in (".xlsx", ".xls"):
            df = pd.read_excel(path)
        else:
            df = pd.read_csv(path, encoding="utf-8", on_bad_lines="skip")
    except Exception as e:
        return pd.DataFrame(), str(e)
    df = normalize_columns(df)
    date_col = infer_date_column(df)
    if date_col:
        df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
    return df, "OK"


def summarize_dataframe(df: pd.DataFrame) -> dict:
    """Resumen para API: registros, columnas, rango fechas, sectores, corredores."""
    date_col = infer_date_column(df)
    rango = None
    if date_col and date_col in df.columns:
        valid = df[date_col].dropna()
        if len(valid) > 0:
            rango = (str(valid.min()), str(valid.max()))
    sectores = []
    if "sector" in df.columns:
        sectores = df["sector"].dropna().astype(str).unique().tolist()
    corredores = []
    if "corredor" in df.columns:
        corredores = df["corredor"].dropna().astype(str).unique().tolist()
    return {
        "total_registros": len(df),
        "columnas": df.columns.tolist(),
        "rango_fechas": rango,
        "sectores": sectores[:20],
        "corredores": corredores[:20],
    }
