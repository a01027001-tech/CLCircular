"""Orquesta el motor de pronóstico sobre datos cargados."""
from pathlib import Path
from typing import Optional

import pandas as pd

from app.config import settings
from app.forecast import (
    forecast_arima,
    regression_volume_multivariate,
    monte_carlo_shrinkage_risk,
    thermal_deviations_alerts,
)
from app.services.data_service import load_uploaded_file, infer_date_column


def _load_and_prepare(path: Path, date_col: Optional[str] = None) -> pd.DataFrame:
    df, msg = load_uploaded_file(path)
    if df.empty:
        return df
    dc = date_col or infer_date_column(df)
    if dc and dc in df.columns:
        df = df.set_index(dc).sort_index()
    return df


def run_demand_projection(
    data_path: Path,
    serie: str = "volumen",
    corridor: Optional[str] = None,
    sector: Optional[str] = None,
    steps: int = 12,
    seasonal_period: int = 12,
) -> dict:
    """Proyección de demanda logística por serie (ARIMA/SARIMA)."""
    df = _load_and_prepare(data_path)
    if df.empty or serie not in df.columns:
        return {"serie": serie, "corridor": corridor, "sector": sector, "puntos": [], "metrica": "demanda_logistica"}
    sub = df
    if corridor and "corredor" in df.columns:
        sub = sub[sub["corredor"].astype(str).str.lower() == corridor.lower()]
    if sector and "sector" in df.columns:
        sub = sub[sub["sector"].astype(str).str.lower() == sector.lower()]
    if sub.empty:
        sub = df
    if isinstance(sub.index, pd.DatetimeIndex):
        agg = sub[serie].resample("MS").sum()
    else:
        agg = sub.groupby(sub.index)[serie].sum().sort_index()
    puntos, err = forecast_arima(agg, steps=steps, seasonal_period=seasonal_period)
    return {
        "serie": serie,
        "corridor": corridor,
        "sector": sector,
        "puntos": puntos,
        "metrica": "demanda_logistica",
        "error": err,
    }


def run_shrinkage_risk(
    data_path: Path,
    sector: Optional[str] = None,
    corridor: Optional[str] = None,
    n_simulations: int = 5000,
) -> dict:
    """Riesgo de merma con Monte Carlo."""
    df = _load_and_prepare(data_path)
    if df.empty:
        return {"riesgo_esperado_pct": 0, "intervalo_confianza_90": (0, 0), "percentiles": []}
    merma_col = "merma_pct" if "merma_pct" in df.columns else None
    if not merma_col and "merma" in df.columns:
        merma_col = "merma"
    if not merma_col:
        return {"riesgo_esperado_pct": 0, "intervalo_confianza_90": (0, 0), "percentiles": []}
    sub = df
    if corridor and "corredor" in df.columns:
        sub = sub[sub["corredor"].astype(str).str.lower() == corridor.lower()]
    if sector and "sector" in df.columns:
        sub = sub[sub["sector"].astype(str).str.lower() == sector.lower()]
    if sub.empty:
        sub = df
    vals = sub[merma_col].dropna().values
    if len(vals) < 3:
        return {"riesgo_esperado_pct": float(vals.mean()) if len(vals) else 0, "intervalo_confianza_90": (0, 0), "percentiles": []}
    out = monte_carlo_shrinkage_risk(vals, n_simulations=n_simulations)
    out["sector"] = sector
    out["corridor"] = corridor
    return out


def run_thermal_alerts(
    data_path: Path,
    temp_objetivo: float = 5.0,
    umbral_alto: float = 8.0,
    umbral_bajo: float = 2.0,
) -> list:
    """Alertas por desviaciones térmicas."""
    df = _load_and_prepare(data_path)
    if df.empty:
        return []
    tc = "temperatura_c"
    if tc not in df.columns and "temperatura" in df.columns:
        tc = "temperatura"
    if tc not in df.columns:
        return []
    ts = df[tc]
    if isinstance(ts.index, pd.DatetimeIndex):
        ts = ts.resample("D").mean()
    return thermal_deviations_alerts(ts, umbral_alto=umbral_alto, umbral_bajo=umbral_bajo, temp_objetivo=temp_objetivo)


def run_corridor_scenarios(
    data_path: Path,
    corridor_col: str = "corredor",
    value_col: str = "volumen",
    steps: int = 12,
) -> list:
    """Escenarios de crecimiento por corredor (México, Texas, Florida)."""
    df = _load_and_prepare(data_path)
    if df.empty or corridor_col not in df.columns or value_col not in df.columns:
        return []
    results = []
    for corr in settings.corridors:
        sub = df[df[corridor_col].astype(str).str.lower() == corr.lower()]
        if sub.empty:
            results.append({
                "corridor": corr,
                "crecimiento_esperado_pct": 0,
                "intervalo": (0, 0),
                "demanda_proyectada": [],
            })
            continue
        if isinstance(sub.index, pd.DatetimeIndex):
            agg = sub[value_col].resample("MS").sum()
        else:
            agg = sub.groupby(sub.index)[value_col].sum().sort_index()
        puntos, _ = forecast_arima(agg, steps=steps, seasonal_period=12)
        if len(puntos) >= 2:
            v0 = puntos[0]["valor"]
            v1 = puntos[-1]["valor"]
            crecimiento = ((v1 - v0) / v0 * 100) if v0 else 0
            li = puntos[-1].get("limite_inferior") or v1 * 0.9
            ls = puntos[-1].get("limite_superior") or v1 * 1.1
            results.append({
                "corridor": corr,
                "crecimiento_esperado_pct": round(crecimiento, 2),
                "intervalo": (round(li, 2), round(ls, 2)),
                "demanda_proyectada": puntos,
            })
        else:
            results.append({"corridor": corr, "crecimiento_esperado_pct": 0, "intervalo": (0, 0), "demanda_proyectada": puntos})
    return results
