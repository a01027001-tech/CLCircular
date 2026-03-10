"""
Motor de proyección: series de tiempo (ARIMA/SARIMA), regresión multivariada y Monte Carlo.
"""
from __future__ import annotations

import warnings
from datetime import datetime, timedelta
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore", category=UserWarning, module="statsmodels")

try:
    from statsmodels.tsa.statespace.sarimax import SARIMAX
    from statsmodels.tsa.arima.model import ARIMA
    HAS_STATS = True
except ImportError:
    HAS_STATS = False


def _ensure_datetime_index(df: pd.DataFrame, date_col: str = "fecha") -> pd.DataFrame:
    """Asegura que exista un índice temporal."""
    out = df.copy()
    if date_col in out.columns:
        out[date_col] = pd.to_datetime(out[date_col], errors="coerce")
        out = out.dropna(subset=[date_col])
        out = out.set_index(date_col).sort_index()
    return out


def forecast_arima(
    series: pd.Series,
    steps: int = 12,
    seasonal_period: Optional[int] = None,
    order: tuple[int, int, int] = (1, 0, 1),
    seasonal_order: Optional[tuple[int, int, int, int]] = None,
) -> tuple[list[dict], Optional[str]]:
    """
    Proyección con ARIMA o SARIMA (estacionalidad agrícola).
    Retorna lista de {fecha, valor, limite_inferior, limite_superior} y mensaje de error si aplica.
    """
    if not HAS_STATS:
        return _fallback_forecast(series, steps), "statsmodels no instalado; usando tendencia simple"

    series = series.dropna()
    if len(series) < 10:
        return _fallback_forecast(series, steps), "Datos insuficientes para ARIMA"

    try:
        if seasonal_period and seasonal_period > 1 and len(series) >= 2 * seasonal_period:
            so = seasonal_order or (1, 0, 1, seasonal_period)
            model = SARIMAX(series, order=order, seasonal_order=so)
        else:
            model = ARIMA(series, order=order)
        fitted = model.fit(disp=False)
        f = fitted.get_forecast(steps=steps)
        pred = f.predicted_mean
        ci = f.conf_int(alpha=0.1)

        fechas = pd.date_range(start=series.index[-1], periods=steps + 1, freq="MS")[1:]
        puntos = []
        for i, d in enumerate(fechas):
            puntos.append({
                "fecha": d.strftime("%Y-%m-%d"),
                "valor": float(pred.iloc[i]),
                "limite_inferior": float(ci.iloc[i, 0]) if ci is not None else None,
                "limite_superior": float(ci.iloc[i, 1]) if ci is not None else None,
            })
        return puntos, None
    except Exception as e:
        return _fallback_forecast(series, steps), str(e)


def _fallback_forecast(series: pd.Series, steps: int) -> list[dict]:
    """Pronóstico simple por tendencia cuando ARIMA falla."""
    series = series.dropna()
    if len(series) == 0:
        return []
    last = series.index[-1]
    if isinstance(last, (datetime, pd.Timestamp)):
        freq = pd.infer_freq(series.index) or "MS"
        fechas = pd.date_range(start=last, periods=steps + 1, freq=freq)[1:]
    else:
        fechas = list(range(int(series.index[-1]) + 1, int(series.index[-1]) + steps + 1))
    media = float(series.mean())
    std = float(series.std()) or 1.0
    puntos = []
    for i, d in enumerate(fechas):
        val = media + (i + 1) * 0.01 * media  # ligera tendencia
        puntos.append({
            "fecha": d.strftime("%Y-%m-%d") if hasattr(d, "strftime") else str(d),
            "valor": val,
            "limite_inferior": val - 1.28 * std,
            "limite_superior": val + 1.28 * std,
        })
    return puntos


def regression_volume_multivariate(
    df: pd.DataFrame,
    target: str = "volumen",
    features: Optional[list[str]] = None,
    steps: int = 6,
    future_covariates: Optional[pd.DataFrame] = None,
) -> tuple[list[dict], dict]:
    """
    Regresión multivariada: volumen vs temperatura, retrasos, tipo de cliente.
    Retorna puntos de proyección y coeficientes del modelo.
    """
    if target not in df.columns:
        return [], {}
    numeric = df.select_dtypes(include=[np.number]).columns.tolist()
    if target not in numeric:
        numeric.append(target)
    feats = features or [c for c in numeric if c != target][:8]
    if not feats:
        feats = numeric[:1]
    X = df[feats].fillna(df[feats].median())
    y = df[target]
    valid = ~(X.isna().any(axis=1) | y.isna())
    X, y = X[valid], y[valid]
    if len(X) < 5:
        return [], {}
    scaler = StandardScaler()
    Xs = scaler.fit_transform(X)
    model = Ridge(alpha=1.0).fit(Xs, y)
    coef = dict(zip(feats, model.coef_.tolist()))
    coef["intercept"] = float(model.intercept_)

    if future_covariates is not None and len(future_covariates) >= steps:
        X_fut = future_covariates[feats].iloc[:steps].fillna(X[feats].median())
        X_fut = scaler.transform(X_fut)
        pred = model.predict(X_fut)
    else:
        pred = np.full(steps, y.mean())
    last_date = df.index[-1] if hasattr(df.index[-1], "strftime") else datetime.now()
    if hasattr(last_date, "strftime"):
        freqs = pd.date_range(start=last_date, periods=steps + 1, freq="MS")[1:]
    else:
        freqs = range(1, steps + 1)
    puntos = [
        {"fecha": d.strftime("%Y-%m-%d") if hasattr(d, "strftime") else str(d), "valor": float(v)}
        for d, v in zip(freqs, pred)
    ]
    return puntos, coef


def monte_carlo_shrinkage_risk(
    merma_historica: np.ndarray,
    n_simulations: int = 5000,
    horizonte: int = 12,
) -> dict:
    """
    Escenarios probabilísticos (Monte Carlo) para riesgo de merma.
    merma_historica: array de porcentajes de merma por período.
    """
    if len(merma_historica) < 3:
        return {"riesgo_esperado_pct": 0.0, "intervalo_confianza_90": (0.0, 0.0), "percentiles": []}
    media = float(np.mean(merma_historica))
    std = float(np.std(merma_historica)) or 0.01
    np.random.seed(42)
    sims = np.random.normal(media, std, (n_simulations, horizonte))
    sims = np.clip(sims, 0, 100)
    promedios = sims.mean(axis=1)
    p5, p50, p95 = np.percentile(promedios, [5, 50, 95])
    percentiles = np.percentile(promedios, [5, 25, 50, 75, 95]).tolist()
    return {
        "riesgo_esperado_pct": float(p50),
        "intervalo_confianza_90": (float(p5), float(p95)),
        "percentiles": percentiles,
    }


def thermal_deviations_alerts(
    temps: pd.Series,
    umbral_alto: float = 8.0,
    umbral_bajo: float = 2.0,
    temp_objetivo: float = 5.0,
) -> list[dict]:
    """
    Alertas por desviaciones térmicas esperadas respecto a objetivo.
    """
    if temps.empty:
        return []
    desv = temps - temp_objetivo
    alertas = []
    for fecha, val in desv.items():
        d = abs(float(val))
        if d >= umbral_alto:
            severidad = "alta"
        elif d >= umbral_bajo:
            severidad = "media"
        else:
            continue
        alertas.append({
            "fecha": fecha.strftime("%Y-%m-%d") if hasattr(fecha, "strftime") else str(fecha),
            "desviacion_c": float(val),
            "umbral": umbral_alto if d >= umbral_alto else umbral_bajo,
            "severidad": severidad,
            "mensaje": f"Desviación térmica {val:+.1f}°C respecto a {temp_objetivo}°C",
        })
    return alertas[-30:]  # últimas 30 alertas
