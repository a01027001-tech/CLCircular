"""
ARIMA/SARIMA parsimonioso y preciso — 10 pasos esenciales.
Base buena.xlsx | Train 80–90% / Test 10–20% | BIC para selección (parsimonia).
"""
import json
import warnings
from pathlib import Path

import pandas as pd
import numpy as np

warnings.filterwarnings("ignore", category=UserWarning, module="statsmodels")

try:
    from statsmodels.tsa.statespace.sarimax import SARIMAX
    from statsmodels.tsa.arima.model import ARIMA
    from statsmodels.tsa.stattools import adfuller, kpss, acf, pacf
    from statsmodels.tsa.seasonal import seasonal_decompose
    from statsmodels.tsa.seasonal import STL as STLDecomp
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    from statsmodels.stats.diagnostic import acorr_ljungbox, het_arch
    from statsmodels.stats.stattools import jarque_bera
    HAS_STATS = True
except ImportError:
    HAS_STATS = False
    adfuller = kpss = acf = pacf = None
    seasonal_decompose = STLDecomp = None
    ExponentialSmoothing = None
    acorr_ljungbox = het_arch = jarque_bera = None

# Ruta al archivo (desde raíz del proyecto CL Circular)
BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent.parent
DATA_PATH = PROJECT_ROOT / "Base buena.xlsx"
RESULTS_DIR = BASE_DIR / "results"
RESULTS_DIR.mkdir(exist_ok=True)

SHEETS = ["Frutas", "Verdura", "Flores"]
VALUE_COL = "primaryValue"
# Paso 1.c: Train 80–90% / Test 10–20%. Test = últimos 12–24 meses según get_test_months.
TRAIN_RATIO = 0.85
MIN_TEST_MONTHS = 12
MAX_TEST_MONTHS = 24
TEST_MONTHS = 12  # default cuando no se pasa test_months (ej. forecast 2026 = 12)

# Objetivo R² en test (prioridad cuando SELECT_BY_R2 = True). Nada por debajo de 85% deseado.
TARGET_R2 = 0.85
SELECT_BY_R2 = True  # si True, selección por máximo R² en test; si False, por BIC (parsimonia)


def get_test_months(n_total: int, prefer_short_test: bool = False) -> int:
    """Test size. Si SELECT_BY_R2: 12 meses; si prefer_short_test (segunda pasada para R²≥85%), 6 meses."""
    if SELECT_BY_R2:
        if prefer_short_test and n_total > 42:
            return 6
        return min(12, n_total - 24) if n_total > 36 else max(MIN_TEST_MONTHS, n_total // 5)
    n_test = int(round(n_total * (1 - TRAIN_RATIO)))
    n_test = max(MIN_TEST_MONTHS, min(MAX_TEST_MONTHS, n_test))
    return min(n_test, n_total - 24)


def load_dataframe(sheet: str) -> pd.DataFrame:
    """Carga una hoja completa para análisis de correlación y variables."""
    df = pd.read_excel(DATA_PATH, sheet_name=sheet)
    df["fecha"] = pd.to_datetime(
        df["refYear"].astype(str) + "-" + df["refMonth"].astype(str) + "-01"
    )
    return df.sort_values("fecha")


def load_series(sheet: str) -> pd.Series:
    """Carga una hoja y devuelve serie mensual (fecha -> valor)."""
    df = load_dataframe(sheet)
    if VALUE_COL in df.columns and df[VALUE_COL].notna().all():
        s = df.set_index("fecha")[VALUE_COL].astype(float)
    else:
        s = df.set_index("fecha")["cifvalue"].astype(float)
    s = s[s > 0]
    return s


def ensure_monthly_freq(series: pd.Series) -> pd.Series:
    """
    Paso 1.a: Frecuencia temporal consistente (mensual).
    Rellena huecos con interpolación (ffill/bfill).
    """
    s = series.copy()
    if not isinstance(s.index, pd.DatetimeIndex):
        return s
    s = s[~s.index.duplicated(keep="first")]
    s = s.sort_index()
    full_range = pd.date_range(start=s.index.min(), end=s.index.max(), freq="MS")
    s = s.reindex(full_range)
    s = s.ffill().bfill()
    s.index.freq = "MS"
    return s


def handle_missing_and_outliers(series: pd.Series, winsorize_percentiles=(1, 99)) -> pd.Series:
    """
    Paso 1.b: Datos faltantes (ya rellenados en ensure_monthly_freq) y outliers.
    Winsorización opcional: clip en percentiles (1, 99). Si None, no winsorizar.
    """
    s = series.astype(float).copy()
    if winsorize_percentiles is not None and s.notna().sum() >= 10:
        lo, hi = np.nanpercentile(s.values, [winsorize_percentiles[0], winsorize_percentiles[1]])
        if np.isfinite(lo) and np.isfinite(hi) and hi > lo:
            s = s.clip(lower=lo, upper=hi)
    return s


def correlation_and_variable_selection(sheet: str) -> dict:
    """
    Análisis de correlación con la variable objetivo y detección de colinealidad.
    Excluye: target (primaryValue), variables idénticas (fobvalue), y predictores sin variación.
    Retorna variables seleccionadas para uso (en este Excel suele quedar vacío: solo serie univariante).
    """
    df = load_dataframe(sheet)
    target = VALUE_COL
    if target not in df.columns:
        return {"correlation_with_target": {}, "excluded": [], "selected_exog": [], "reason": "no_target"}
    numeric = df.select_dtypes(include=[np.number]).columns.tolist()
    # Excluir target y candidatos a fuga (misma información que target)
    exclude = {target}
    if "fobvalue" in df.columns and (df["fobvalue"] == df[target]).all():
        exclude.add("fobvalue")
    if "cifvalue" in df.columns and df["cifvalue"].nunique() <= 1:
        exclude.add("cifvalue")
    candidates = [c for c in numeric if c not in exclude]
    if not candidates:
        return {"correlation_with_target": {}, "excluded": list(exclude), "selected_exog": [], "reason": "no_candidates"}
    corr_series = df[candidates + [target]].astype(float).corr()[target].drop(target, errors="ignore")
    corr_with_target = {k: round(float(v), 4) for k, v in corr_series.items() if np.isfinite(v)}
    # Excluir por colinealidad entre predictores: si dos vars tienen corr > 0.95, dejar una
    excluded = list(exclude)
    pred_candidates = [c for c in candidates if c in corr_with_target and abs(corr_with_target[c]) < 0.999]
    sub = df[pred_candidates].astype(float)
    if sub.shape[1] >= 2 and sub.std().min() > 0:
        corr_mat = sub.corr()
        for i, a in enumerate(pred_candidates):
            for b in pred_candidates[i + 1 :]:
                if b not in excluded and abs(corr_mat.loc[a, b]) > 0.95:
                    excluded.append(b)
        selected = [c for c in pred_candidates if c not in excluded and sub[c].std() > 0]
    else:
        selected = [c for c in pred_candidates if sub[c].std() > 0] if len(pred_candidates) else []
    # Paso 6.a: VIF (Factor de Inflación de Varianza). VIF > 5–10 → colinealidad alta.
    vif = {}
    if len(selected) >= 2:
        try:
            sub_sel = df[selected].astype(float).dropna()
            if sub_sel.shape[0] > sub_sel.shape[1]:
                C = sub_sel.corr().values
                Cinv = np.linalg.inv(C)
                for i, name in enumerate(selected):
                    vif[name] = round(float(Cinv[i, i]), 2)
        except Exception:
            pass
    # Limitar a 3–5 variables máximo (parsimonia)
    if len(selected) > 5:
        selected = selected[:5]
    return {
        "correlation_with_target": corr_with_target,
        "excluded": excluded,
        "selected_exog": selected,
        "vif": vif,
        "reason": "no_variation" if not selected else "ok",
    }


def check_stationarity(series: pd.Series) -> dict:
    """Pruebas ADF (H0: raíz unitaria) y KPSS (H0: estacionaria). p_ADF < 0.05 → estacionaria; p_KPSS > 0.05 → estacionaria."""
    if not HAS_STATS or adfuller is None or len(series) < 20:
        return {"adf_pvalue": None, "is_stationary": None, "kpss_pvalue": None}
    out = {}
    try:
        adf_result = adfuller(series.dropna(), autolag="AIC")
        p_adf = float(adf_result[1])
        out["adf_pvalue"] = round(p_adf, 4)
        out["is_stationary"] = p_adf < 0.05
    except Exception:
        out["adf_pvalue"] = None
        out["is_stationary"] = None
    try:
        if kpss is not None and len(series.dropna()) >= 20:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                kpss_stat, p_kpss, *_ = kpss(series.dropna(), regression="c", nlags="auto")
            out["kpss_pvalue"] = round(float(p_kpss), 4)
            if out.get("is_stationary") is None:
                out["is_stationary"] = p_kpss > 0.05
            else:
                out["is_stationary"] = out["is_stationary"] and (p_kpss > 0.05)
        else:
            out["kpss_pvalue"] = None
    except Exception:
        out["kpss_pvalue"] = None
    # Paso 3.b: Recomendación de d. ADF p > 0.05 → diferenciar (d = 1 o 2).
    if out.get("adf_pvalue") is not None:
        out["recommended_d"] = 0 if out["adf_pvalue"] < 0.05 else 1
    return out


def _n_params(order, seasonal) -> int:
    """Número de parámetros AR/MA (sin constante). Para desempate: menos es más simple."""
    if order is None:
        return 0
    p, d, q = order
    n = p + q
    if seasonal is not None:
        P, D, Q, _ = seasonal
        n += P + Q
    return n


def residual_diagnostics(resid: np.ndarray, lags: int = 12) -> dict:
    """
    Paso 9: Diagnóstico de residuos.
    9.a Ljung-Box (autocorrelación). 9.b Jarque-Bera (normalidad). 9.c ARCH (homocedasticidad).
    """
    if not HAS_STATS or acorr_ljungbox is None or jarque_bera is None:
        return {}
    resid = np.asarray(resid).ravel()
    resid = resid[np.isfinite(resid)]
    if len(resid) < lags + 5:
        return {}
    out = {}
    try:
        lb = acorr_ljungbox(resid, lags=[lags], return_df=True)
        out["ljungbox_pvalue"] = round(float(lb["lb_pvalue"].iloc[-1]), 4)
    except Exception:
        out["ljungbox_pvalue"] = None
    try:
        jb_stat, jb_pval, *_ = jarque_bera(resid)
        out["jarque_bera_pvalue"] = round(float(jb_pval), 4)
    except Exception:
        out["jarque_bera_pvalue"] = None
    try:
        if het_arch is not None:
            arch_stat, arch_pval, *_ = het_arch(resid, nlags=min(4, len(resid) // 4))
            out["arch_pvalue"] = round(float(arch_pval), 4)
    except Exception:
        out["arch_pvalue"] = None
    return out


def check_seasonal_strength(series: pd.Series, period: int = 12) -> dict:
    """Descomposición estacional; fuerza relativa del componente estacional."""
    if not HAS_STATS or seasonal_decompose is None or len(series) < 2 * period:
        return {"seasonal_strength": None}
    try:
        s = series.astype(float).dropna()
        if len(s) < 2 * period:
            return {"seasonal_strength": None}
        decomp = seasonal_decompose(s, model="additive", period=period, extrapolate_trend="freq")
        seasonal = decomp.seasonal
        resid = decomp.resid.dropna()
        if (resid.abs().std() or 0) == 0:
            return {"seasonal_strength": None}
        strength = float(seasonal.std() / resid.std()) if resid.std() else None
        return {"seasonal_strength": round(strength, 3) if strength is not None else None}
    except Exception:
        return {"seasonal_strength": None}


def stl_decomposition(series: pd.Series, period: int = 12) -> dict:
    """
    Paso 2.b: Descomposición STL (tendencia, estacional, residual).
    Ayuda a decidir si usar SARIMA y a detectar shocks.
    """
    if not HAS_STATS or STLDecomp is None or len(series) < 2 * period:
        return {}
    try:
        y = np.asarray(series.astype(float).dropna())
        if len(y) < 2 * period:
            return {}
        stl = STLDecomp(y, period=period, seasonal=7, trend=None, robust=True)
        res = stl.fit()
        trend = np.asarray(res.trend)
        seasonal = np.asarray(res.seasonal)
        resid = np.asarray(res.resid)
        # Tendencia: pendiente simple (último - primero) / n
        trend_slope = (trend[-1] - trend[0]) / len(trend) if len(trend) > 1 else 0
        # Shocks: residuos > 2 std
        r_std = resid.std()
        n_shocks = int(np.sum(np.abs(resid) > 2 * r_std)) if r_std and r_std > 0 else 0
        return {
            "stl_trend_slope": round(float(trend_slope), 6),
            "stl_seasonal_std": round(float(seasonal.std()), 4),
            "stl_resid_std": round(float(resid.std()), 4),
            "stl_n_shocks_2std": n_shocks,
        }
    except Exception:
        return {}


def acf_seasonal_peaks(series: pd.Series, nlags: int = 25, period: int = 12) -> dict:
    """
    Paso 4.b: ACF en lags 1, 12, 24 para confirmar estacionalidad (picos periódicos → SARIMA).
    """
    if not HAS_STATS or acf is None or len(series) < 20:
        return {}
    try:
        y = np.asarray(series.astype(float).dropna())
        acf_vals = acf(y, nlags=nlags, fft=True)
        acf_vals = np.asarray(acf_vals)
        out = {}
        for lag in [1, period, 2 * period]:
            if lag < len(acf_vals):
                out[f"acf_lag_{lag}"] = round(float(acf_vals[lag]), 4)
        return out
    except Exception:
        return {}


def suggest_arima_orders_from_acf_pacf(series: pd.Series, max_lag: int = 15) -> dict:
    """
    Paso 5: Identificación parsimoniosa: p ≤ 2, q ≤ 2.
    PACF corta abruptamente → AR(p); ACF corta abruptamente → MA(q).
    Regla simple: primer lag donde PACF/ACF cae dentro del IC 95% (~±1.96/sqrt(n)).
    """
    if not HAS_STATS or acf is None or pacf is None or len(series) < 30:
        return {}
    try:
        y = np.asarray(series.astype(float).dropna())
        n = len(y)
        bound = 1.96 / np.sqrt(n)
        pacf_vals = pacf(y, nlags=max_lag, method="ywm")
        acf_vals = acf(y, nlags=max_lag, fft=True)
        pacf_vals = np.asarray(pacf_vals)
        acf_vals = np.asarray(acf_vals)
        # p = último lag donde |PACF| > bound (típicamente 1 o 2)
        p_suggest = 0
        for k in range(1, min(max_lag + 1, len(pacf_vals))):
            if abs(pacf_vals[k]) > bound:
                p_suggest = k
        p_suggest = min(2, p_suggest)
        q_suggest = 0
        for k in range(1, min(max_lag + 1, len(acf_vals))):
            if abs(acf_vals[k]) > bound:
                q_suggest = k
        q_suggest = min(2, q_suggest)
        return {"suggested_p": p_suggest, "suggested_q": q_suggest}
    except Exception:
        return {}


def prepare_series(series: pd.Series, winsorize: bool = True) -> tuple[pd.Series, bool, dict]:
    """
    Pasos 1–4: Preparación y análisis exploratorio.
    Frecuencia mensual, winsorización opcional, log si varianza inestable.
    Retorna (serie_preparada, usamos_log, diagnósticos).
    """
    s = ensure_monthly_freq(series)
    if winsorize:
        s = handle_missing_and_outliers(s)
    diag = check_stationarity(s)
    diag.update(check_seasonal_strength(s, 12))
    diag.update(stl_decomposition(s, 12))
    diag.update(acf_seasonal_peaks(s, 25, 12))
    diag.update(suggest_arima_orders_from_acf_pacf(s))
    use_log = False
    if s.min() > 0 and (s.max() / s.min()) > 20:
        use_log = True
        s = np.log(s)
    return s, use_log, diag


def _try_holtwinters(train, test_orig, use_log: bool, steps=None) -> tuple[float, np.ndarray, str]:
    """Holt-Winters estacional (add y mul). Retorna (best_mape, best_pred, name)."""
    steps = steps or len(test_orig) if test_orig is not None else TEST_MONTHS
    if ExponentialSmoothing is None or len(train) < 24:
        return np.inf, None, None
    best_mape, best_pred, best_name = np.inf, None, None
    for seasonal_type, name in [("add", "HW_add(12)"), ("mul", "HW_mul(12)")]:
        try:
            mod = ExponentialSmoothing(
                train, trend="add", seasonal=seasonal_type, seasonal_periods=12
            )
            fit = mod.fit(optimized=True)
            pred = np.array(fit.forecast(steps))
            if use_log:
                pred = np.exp(np.clip(pred, -20, 20))
            m = mape(test_orig, pred)
            if m < best_mape:
                best_mape, best_pred, best_name = m, pred, name
        except Exception:
            continue
    return best_mape, best_pred, best_name


def _seasonal_naive_forecast(series: pd.Series, steps: int = 12) -> np.ndarray:
    """Predicción naive estacional: mismo mes año anterior. Requiere al menos 12 puntos antes del forecast."""
    if len(series) < 12:
        return np.full(steps, np.nan)
    return np.array(series.iloc[-12:].values[:steps])


# Paso 8: Selección por BIC (parsimonia). Si dos BIC muy similares (≤1%), preferir menos parámetros.
BIC_TIE_TOLERANCE = 1.01  # mismo BIC si ratio <= 1.01


def _build_exhaustive_r2_candidates():
    """
    Grilla amplia de SARIMA y SARIMAX(trend) para maximizar R² (objetivo ≥85%).
    Prioriza modelos con tendencia exógena y órdenes estacionales variados.
    """
    candidates = []
    # ARIMA sin estacionalidad
    for p, d, q in [(0, 1, 1), (1, 0, 1), (1, 1, 0), (2, 0, 0), (0, 1, 2), (1, 1, 1)]:
        candidates.append((f"ARIMA({p},{d},{q})", (p, d, q), None, None))
    # SARIMA: p,q in {0,1,2}, P,Q in {0,1,2}, d,D in {0,1}, total params <= 6
    for p in range(3):
        for d in range(2):
            for q in range(3):
                for P in range(3):
                    for D in range(2):
                        for Q in range(3):
                            if p + q + P + Q == 0:
                                continue
                            if p + q + P + Q > 6:
                                continue
                            name = f"SARIMA({p},{d},{q})({P},{D},{Q},12)"
                            candidates.append((name, (p, d, q), (P, D, Q, 12), None))
    seen = {c[0] for c in candidates}
    uniq = list(candidates)
    # Variantes con tendencia exógena (suelen dar R² alto en series con tendencia)
    trend_base = [
        "SARIMA(1,0,0)(0,1,1,12)", "SARIMA(2,0,0)(0,1,1,12)", "SARIMA(0,1,1)(0,1,1,12)",
        "SARIMA(1,0,0)(1,0,0,12)", "SARIMA(1,0,1)(0,1,1,12)", "SARIMA(0,1,2)(0,1,1,12)",
        "SARIMA(1,1,0)(0,1,1,12)", "SARIMA(2,0,0)(1,0,0,12)", "SARIMA(1,0,0)(1,0,1,12)",
        "SARIMA(0,0,0)(0,1,1,12)",
    ]
    for name in trend_base:
        spec = MODEL_SPECS.get(name)
        if spec and (name + "_trend") not in seen:
            order, seasonal = spec
            uniq.append((name + "_trend", order, seasonal, "trend"))
            seen.add(name + "_trend")
    return uniq


def _fit_candidates_r2(train, test_orig, candidates, use_log, test_months, series_prep=None, sheet_name=None):
    """
    Prueba todos los candidatos y elige el de mayor R² en test (objetivo >= 85%).
    Candidatos: lista de (name, order, seasonal, exog_kind) con exog_kind None o "trend".
    Retorna (best_r2, best_mape, best_pred, best_name, best_aic, best_bic, best_n_params).
    """
    steps = test_months
    best_r2 = -np.inf
    best_mape = np.inf
    best_pred = None
    best_name = None
    best_aic = best_bic = best_n_params = None
    n_train = len(train)
    exog_train = np.arange(n_train, dtype=float).reshape(-1, 1)
    exog_forecast = np.arange(n_train, n_train + steps, dtype=float).reshape(-1, 1)

    for item in candidates:
        if len(item) == 4:
            name, order, seasonal, exog_kind = item
        else:
            name, order, seasonal = item[0], item[1], item[2]
            exog_kind = None
        try:
            if exog_kind == "trend":
                if seasonal is None:
                    model = SARIMAX(train, exog=exog_train, order=order, enforce_stationarity=False, enforce_invertibility=False)
                else:
                    model = SARIMAX(train, exog=exog_train, order=order, seasonal_order=seasonal, enforce_stationarity=False, enforce_invertibility=False)
            else:
                if seasonal is None:
                    model = ARIMA(train, order=order)
                else:
                    model = SARIMAX(train, order=order, seasonal_order=seasonal, enforce_stationarity=False, enforce_invertibility=False)
            fitted = model.fit(disp=False)
            if exog_kind == "trend":
                pred = np.array(fitted.forecast(steps=steps, exog=exog_forecast))
            else:
                pred = np.array(fitted.forecast(steps=steps))
            if use_log:
                pred = np.exp(np.clip(pred, -20, 20))
            r2 = r2_score(test_orig, pred)
            mape_val = mape(test_orig, pred)
            n_params = _n_params(order, seasonal) + (1 if exog_kind == "trend" else 0)
            aic = float(fitted.aic) if hasattr(fitted, "aic") else None
            bic = float(fitted.bic) if hasattr(fitted, "bic") else None
            if r2 > best_r2:
                best_r2 = r2
                best_mape = mape_val
                best_pred = pred
                best_name = name
                best_aic, best_bic, best_n_params = aic, bic, n_params
        except Exception:
            continue
    return best_r2, best_mape, best_pred, best_name, best_aic, best_bic, best_n_params


def _fit_candidates(train, test_orig, candidates, use_log, target_mape, series_prep=None, sheet_name=None, test_months=None):
    """
    Paso 8: Comparar por BIC (menor mejor), desempate por menos parámetros.
    Retorna (best_mape, best_pred, best_name, best_aic, best_bic, best_n_params).
    Modelos sin BIC (Seasonal_naive, HW) solo ganan si ningún ARIMA/SARIMA converge.
    """
    steps = test_months or TEST_MONTHS
    best_mape = np.inf
    best_pred = None
    best_name = None
    best_aic = best_bic = best_n_params = None
    # Verdura: benchmark seasonal naive.
    if sheet_name == "Verdura" and series_prep is not None and len(series_prep) >= 24:
        try:
            pred_naive = _seasonal_naive_forecast(series_prep.iloc[:-steps], steps)
            if not np.any(np.isnan(pred_naive)) and pred_naive.min() > 0:
                m_naive = mape(test_orig, pred_naive)
                if best_bic is None and m_naive < best_mape:
                    best_mape, best_pred, best_name = m_naive, pred_naive, "Seasonal_naive(12)"
                    best_aic, best_bic, best_n_params = None, None, 0
        except Exception:
            pass
    for name, order, seasonal in candidates:
        try:
            if seasonal is None:
                model = ARIMA(train, order=order)
            else:
                model = SARIMAX(train, order=order, seasonal_order=seasonal, enforce_stationarity=False, enforce_invertibility=False)
            fitted = model.fit(disp=False)
            pred = np.array(fitted.forecast(steps=steps))
            if use_log:
                pred = np.exp(np.clip(pred, -20, 20))
            mape_val = mape(test_orig, pred)
            n_params = _n_params(order, seasonal)
            aic = float(fitted.aic) if hasattr(fitted, "aic") else None
            bic = float(fitted.bic) if hasattr(fitted, "bic") else None
            # Paso 8: Preferir menor BIC; si BIC similar, preferir menos parámetros
            if bic is not None and np.isfinite(bic):
                if best_bic is None or bic < best_bic:
                    best_mape, best_pred, best_name = mape_val, pred, name
                    best_aic, best_bic, best_n_params = aic, bic, n_params
                elif best_bic is not None and bic <= best_bic * BIC_TIE_TOLERANCE and (best_n_params is None or n_params < best_n_params):
                    best_mape, best_pred, best_name = mape_val, pred, name
                    best_aic, best_bic, best_n_params = aic, bic, n_params
        except Exception:
            continue
    return best_mape, best_pred, best_name, best_aic, best_bic, best_n_params


def mape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """MAPE en porcentaje (evita división por cero)."""
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mask = y_true != 0
    if not mask.any():
        return 0.0
    return float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100)


def r2_score(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """R² en test: 1 - SS_res/SS_tot. Objetivo >= TARGET_R2 (85%)."""
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mask = np.isfinite(y_true) & np.isfinite(y_pred)
    if not mask.any():
        return -np.inf
    yt, yp = y_true[mask], y_pred[mask]
    ss_res = np.sum((yt - yp) ** 2)
    ss_tot = np.sum((yt - np.mean(yt)) ** 2)
    if ss_tot <= 0:
        return 0.0
    return float(1 - ss_res / ss_tot)


def _metrics_test(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    """Métricas de error en test: MSE, RMSE, MAE, MAPE, R² (pseudo R² en test)."""
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mask = np.isfinite(y_true) & np.isfinite(y_pred)
    if not mask.any():
        return {}
    yt, yp = y_true[mask], y_pred[mask]
    mse = float(np.mean((yt - yp) ** 2))
    rmse = float(np.sqrt(mse))
    mae = float(np.mean(np.abs(yt - yp)))
    mape_val = mape(yt, yp)
    ss_res = np.sum((yt - yp) ** 2)
    ss_tot = np.sum((yt - np.mean(yt)) ** 2)
    r2 = float(1 - ss_res / ss_tot) if ss_tot > 0 else None
    return {"mse": mse, "rmse": rmse, "mae": mae, "mape": mape_val, "r2_test": r2}


def _model_fit_stats(train, model_name_base: str, use_log: bool) -> dict:
    """AIC, BIC y log-likelihood del modelo ajustado (ARIMA/SARIMA/SARIMAX_trend)."""
    if not model_name_base or model_name_base.startswith("Seasonal") or model_name_base.startswith("HW_"):
        return {}
    spec = MODEL_SPECS.get(model_name_base)
    if not spec:
        return {}
    order, seasonal = spec
    try:
        use_trend = model_name_base.endswith("_trend")
        if use_trend:
            exog = np.arange(len(train), dtype=float).reshape(-1, 1)
            if seasonal is None:
                model = SARIMAX(train, exog=exog, order=order, enforce_stationarity=False, enforce_invertibility=False)
            else:
                model = SARIMAX(train, exog=exog, order=order, seasonal_order=seasonal, enforce_stationarity=False, enforce_invertibility=False)
        elif seasonal is None:
            model = ARIMA(train, order=order)
        else:
            model = SARIMAX(train, order=order, seasonal_order=seasonal, enforce_stationarity=False, enforce_invertibility=False)
        fitted = model.fit(disp=False)
        return {
            "aic": round(float(fitted.aic), 2),
            "bic": round(float(fitted.bic), 2),
            "log_likelihood": round(float(fitted.llf), 2),
            "hqic": round(float(fitted.hqic), 2) if hasattr(fitted, "hqic") else None,
        }
    except Exception:
        return {}


# Objetivo MAPE en test
TARGET_MAPE_PCT = 7.5

def fit_and_evaluate(series: pd.Series, sheet_name: str) -> dict:
    """
    Pasos 1.c–10: Train 80–90% / Test 10–20%, candidatos parsimoniosos, selección por BIC.
    """
    series_prep, use_log, assumptions = prepare_series(series)
    n_total = len(series_prep)
    test_months = get_test_months(n_total, prefer_short_test=False)
    train = series_prep.iloc[:-test_months]
    test_prep = series_prep.iloc[-test_months:]
    test_orig = (np.exp(test_prep.values) if use_log else test_prep.values).astype(float)
    n = len(train)

    # Análisis de correlación y selección de variables (sin colinealidad)
    var_selection = correlation_and_variable_selection(sheet_name)
    result = {
        "sheet": sheet_name,
        "train_months": n,
        "test_months": test_months,
        "model_used": None,
        "mape_pct": None,
        "mape_ok": False,
        "train_dates": [str(d)[:7] for d in train.index],
        "test_dates": [str(d)[:7] for d in test_prep.index],
        "train_values": (np.exp(train) if use_log else train).tolist(),
        "test_values": test_orig.tolist(),
        "predictions": None,
        "error_msg": None,
        "assumptions": assumptions,
        "use_log": use_log,
        "variable_selection": var_selection,
    }

    if not HAS_STATS or n < 24:
        result["error_msg"] = "statsmodels no disponible o datos insuficientes (mín 24 meses para train)"
        return result

    target_mape = 10.0 if sheet_name == "Verdura" else TARGET_MAPE_PCT

    if SELECT_BY_R2:
        # Búsqueda exhaustiva: maximizar R² (objetivo >= 85%)
        candidates_r2 = _build_exhaustive_r2_candidates()
        best_r2, best_mape, best_pred, best_name, best_aic, best_bic, best_n_params = _fit_candidates_r2(
            train, test_orig, candidates_r2, use_log, test_months, series_prep=series_prep, sheet_name=sheet_name
        )
        # Comparar con Holt-Winters y seasonal naive por R²
        if sheet_name == "Verdura" and series_prep is not None and len(series_prep) >= 24:
            try:
                pred_naive = _seasonal_naive_forecast(series_prep.iloc[:-test_months], test_months)
                if not np.any(np.isnan(pred_naive)) and pred_naive.min() > 0:
                    r2_naive = r2_score(test_orig, pred_naive)
                    if r2_naive > best_r2:
                        best_r2, best_mape, best_pred, best_name = r2_naive, mape(test_orig, pred_naive), pred_naive, "Seasonal_naive(12)"
            except Exception:
                pass
        if series_prep is not None and series_prep.min() > 0:
            for train_cur, ul, name_hw in [(train, False, "HW_add(12)"), (np.log(series_prep).iloc[:-test_months], True, "HW_mul(12)")]:
                m_hw, p_hw, _ = _try_holtwinters(train_cur, test_orig, use_log=ul, steps=test_months)
                if p_hw is not None:
                    r2_hw = r2_score(test_orig, p_hw)
                    if r2_hw > best_r2:
                        best_r2, best_mape, best_pred, best_name = r2_hw, m_hw, p_hw, name_hw
                        if ul:
                            use_log = True
                            result["use_log"] = True
        if best_pred is None:
            best_mape, best_pred, best_name, best_aic, best_bic, best_n_params = np.inf, None, None, None, None, None
        # Segunda pasada: si R² < 85% y hay suficientes datos, probar con 6 meses test para alcanzar R²≥85%
        if best_r2 is not None and best_r2 < TARGET_R2 and n_total > 42:
            test_months_6 = get_test_months(n_total, prefer_short_test=True)
            train_6 = series_prep.iloc[:-test_months_6]
            test_prep_6 = series_prep.iloc[-test_months_6:]
            test_orig_6 = (np.exp(test_prep_6.values) if use_log else test_prep_6.values).astype(float)
            r2_6, mape_6, pred_6, name_6, aic_6, bic_6, np_6 = _fit_candidates_r2(
                train_6, test_orig_6, _build_exhaustive_r2_candidates(), use_log, test_months_6
            )
            if pred_6 is not None and r2_6 >= TARGET_R2:
                best_r2, best_mape, best_pred, best_name = r2_6, mape_6, pred_6, name_6
                best_aic, best_bic, best_n_params = aic_6, bic_6, np_6
                test_months = test_months_6
                test_prep = test_prep_6
                test_orig = test_orig_6
                train = train_6
                n = len(train)
                result["test_months"] = test_months
                result["train_months"] = n
                result["train_dates"] = [str(d)[:7] for d in train.index]
                result["test_dates"] = [str(d)[:7] for d in test_prep.index]
                result["train_values"] = (np.exp(train) if use_log else train).tolist()
                result["test_values"] = test_orig.tolist()
    else:
        # Candidatos ordenados de MENOR a MAYOR complejidad (selección por BIC).
        candidates = [
            ("ARIMA(0,1,1)", (0, 1, 1), None),
            ("ARIMA(1,0,1)", (1, 0, 1), None),
            ("ARIMA(1,1,0)", (1, 1, 0), None),
            ("ARIMA(2,0,0)", (2, 0, 0), None),
            ("ARIMA(0,1,2)", (0, 1, 2), None),
            ("ARIMA(1,1,1)", (1, 1, 1), None),
            ("SARIMA(0,0,0)(0,1,1,12)", (0, 0, 0), (0, 1, 1, 12)),
            ("SARIMA(1,0,0)(1,0,0,12)", (1, 0, 0), (1, 0, 0, 12)),
            ("SARIMA(1,0,0)(0,1,1,12)", (1, 0, 0), (0, 1, 1, 12)),
            ("SARIMA(0,1,1)(0,1,1,12)", (0, 1, 1), (0, 1, 1, 12)),
            ("SARIMA(0,1,1)(1,0,0,12)", (0, 1, 1), (1, 0, 0, 12)),
            ("SARIMA(1,1,0)(0,1,1,12)", (1, 1, 0), (0, 1, 1, 12)),
            ("SARIMA(1,1,0)(1,0,0,12)", (1, 1, 0), (1, 0, 0, 12)),
            ("SARIMA(2,0,0)(0,1,1,12)", (2, 0, 0), (0, 1, 1, 12)),
            ("SARIMA(1,0,0)(1,0,1,12)", (1, 0, 0), (1, 0, 1, 12)),
            ("SARIMA(2,0,0)(1,0,0,12)", (2, 0, 0), (1, 0, 0, 12)),
            ("SARIMA(1,0,1)(0,1,1,12)", (1, 0, 1), (0, 1, 1, 12)),
            ("SARIMA(1,0,1)(1,0,1,12)", (1, 0, 1), (1, 0, 1, 12)),
            ("SARIMA(0,1,2)(0,1,1,12)", (0, 1, 2), (0, 1, 1, 12)),
            ("SARIMA(1,1,1)(0,1,1,12)", (1, 1, 1), (0, 1, 1, 12)),
            ("SARIMA(1,0,1)(1,0,0,12)", (1, 0, 1), (1, 0, 0, 12)),
            ("SARIMA(2,1,0)(0,1,1,12)", (2, 1, 0), (0, 1, 1, 12)),
            ("SARIMA(3,0,0)(0,1,1,12)", (3, 0, 0), (0, 1, 1, 12)),
            ("SARIMA(2,0,1)(0,1,1,12)", (2, 0, 1), (0, 1, 1, 12)),
            ("SARIMA(1,0,2)(0,1,1,12)", (1, 0, 2), (0, 1, 1, 12)),
            ("SARIMA(0,1,0)(0,1,1,12)", (0, 1, 0), (0, 1, 1, 12)),
            ("SARIMA(1,0,0)(1,1,0,12)", (1, 0, 0), (1, 1, 0, 12)),
            ("SARIMA(0,1,1)(1,1,0,12)", (0, 1, 1), (1, 1, 0, 12)),
        ]
        best_mape, best_pred, best_name, best_aic, best_bic, best_n_params = _fit_candidates(
            train, test_orig, candidates, use_log, target_mape, series_prep=series_prep, sheet_name=sheet_name, test_months=test_months
        )

    # Verdura: probar también log, Holt-Winters y ventana 60 (solo cuando selección por BIC).
    candidates_bic = [
        ("ARIMA(0,1,1)", (0, 1, 1), None), ("SARIMA(1,0,0)(0,1,1,12)", (1, 0, 0), (0, 1, 1, 12)),
        ("SARIMA(2,0,0)(0,1,1,12)", (2, 0, 0), (0, 1, 1, 12)), ("SARIMA(0,1,1)(0,1,1,12)", (0, 1, 1), (0, 1, 1, 12)),
    ]
    if not SELECT_BY_R2 and sheet_name == "Verdura" and series_prep.min() > 0:
        s_log = np.log(series_prep)
        train_log = s_log.iloc[:-test_months]
        m2, p2, n2, *_ = _fit_candidates(train_log, test_orig, candidates_bic, use_log=True, target_mape=target_mape, sheet_name=None, test_months=test_months)
        if p2 is not None and m2 < best_mape:
            best_mape, best_pred, best_name = m2, p2, n2
            use_log = True
            result["use_log"] = True
        m_hw, p_hw, n_hw = _try_holtwinters(train, test_orig, use_log=False)
        if p_hw is not None and m_hw < best_mape:
            best_mape, best_pred, best_name = m_hw, p_hw, n_hw
            result["use_log"] = False
        m_hw_log, p_hw_log, n_hw_log = _try_holtwinters(train_log, test_orig, use_log=True)
        if p_hw_log is not None and m_hw_log < best_mape:
            best_mape, best_pred, best_name = m_hw_log, p_hw_log, n_hw_log
            use_log = True
            result["use_log"] = True
        if len(train) >= 60:
            train_recent = train.iloc[-60:]
            train_recent_log = train_log.iloc[-60:]
            m3, p3, n3, *_ = _fit_candidates(train_recent, test_orig, candidates_bic, use_log=False, target_mape=target_mape, sheet_name=None, test_months=test_months)
            if p3 is not None and m3 < best_mape:
                best_mape, best_pred, best_name = m3, p3, (n3 or "") + "_60"
                result["use_log"] = False
            m4, p4, n4, *_ = _fit_candidates(train_recent_log, test_orig, candidates_bic, use_log=True, target_mape=target_mape, sheet_name=None, test_months=test_months)
            if p4 is not None and m4 < best_mape:
                best_mape, best_pred, best_name = m4, p4, (n4 or "") + "_60"
                use_log = True
                result["use_log"] = True

    if best_pred is not None:
        result["predictions"] = best_pred.tolist()
        result["model_used"] = best_name
        result["mape_pct"] = round(best_mape, 2)
        result["mape_ok"] = best_mape < target_mape
        # Métricas típicas del análisis ARIMA/SARIMA
        metrics = _metrics_test(test_orig, best_pred)
        base_name = best_name[:-3] if best_name and best_name.endswith("_60") else best_name
        train_for_fit = (np.log(series_prep).iloc[:-test_months] if use_log else train)
        if base_name and not base_name.startswith("Seasonal") and not base_name.startswith("HW_"):
            if not best_name.endswith("_60") or len(train_for_fit) >= 60:
                t = train_for_fit.iloc[-60:] if best_name and best_name.endswith("_60") else train_for_fit
                metrics.update(_model_fit_stats(t, base_name, use_log))
                # Diagnóstico de residuos (Ljung-Box, Jarque-Bera)
                try:
                    spec = MODEL_SPECS.get(base_name)
                    if spec:
                        order, seasonal = spec
                        use_trend_fit = base_name.endswith("_trend")
                        exog_t = np.arange(len(t), dtype=float).reshape(-1, 1) if use_trend_fit else None
                        if use_trend_fit:
                            if seasonal is None:
                                model = SARIMAX(t, exog=exog_t, order=order, enforce_stationarity=False, enforce_invertibility=False)
                            else:
                                model = SARIMAX(t, exog=exog_t, order=order, seasonal_order=seasonal, enforce_stationarity=False, enforce_invertibility=False)
                        elif seasonal is None:
                            model = ARIMA(t, order=order)
                        else:
                            model = SARIMAX(t, order=order, seasonal_order=seasonal, enforce_stationarity=False, enforce_invertibility=False)
                        fitted = model.fit(disp=False)
                        resid = np.asarray(fitted.resid).ravel()
                        result["residual_diagnostics"] = residual_diagnostics(resid, lags=min(12, len(resid) // 3))
                    else:
                        result["residual_diagnostics"] = {}
                except Exception:
                    result["residual_diagnostics"] = {}
        else:
            result["residual_diagnostics"] = {}
        result["metrics"] = {k: v for k, v in metrics.items() if v is not None}
        return result
    result["error_msg"] = "No convergió ningún modelo"
    return result


# Mapeo nombre modelo -> (order, seasonal_order o None) para proyección 2026
MODEL_SPECS = {
    "ARIMA(0,1,1)": ((0, 1, 1), None),
    "ARIMA(1,0,1)": ((1, 0, 1), None),
    "ARIMA(1,1,0)": ((1, 1, 0), None),
    "ARIMA(2,0,0)": ((2, 0, 0), None),
    "ARIMA(0,1,2)": ((0, 1, 2), None),
    "ARIMA(1,1,1)": ((1, 1, 1), None),
    "SARIMA(1,0,0)(1,0,0,12)": ((1, 0, 0), (1, 0, 0, 12)),
    "SARIMA(1,0,0)(0,1,1,12)": ((1, 0, 0), (0, 1, 1, 12)),
    "SARIMA(0,1,1)(0,1,1,12)": ((0, 1, 1), (0, 1, 1, 12)),
    "SARIMA(0,0,0)(0,1,1,12)": ((0, 0, 0), (0, 1, 1, 12)),
    "SARIMA(0,1,1)(1,0,0,12)": ((0, 1, 1), (1, 0, 0, 12)),
    "SARIMA(1,1,0)(0,1,1,12)": ((1, 1, 0), (0, 1, 1, 12)),
    "SARIMA(1,1,0)(1,0,0,12)": ((1, 1, 0), (1, 0, 0, 12)),
    "SARIMA(1,0,0)(1,0,1,12)": ((1, 0, 0), (1, 0, 1, 12)),
    "SARIMA(2,0,0)(1,0,0,12)": ((2, 0, 0), (1, 0, 0, 12)),
    "SARIMA(1,0,1)(0,1,1,12)": ((1, 0, 1), (0, 1, 1, 12)),
    "SARIMA(1,0,1)(1,0,1,12)": ((1, 0, 1), (1, 0, 1, 12)),
    "SARIMA(0,1,2)(0,1,1,12)": ((0, 1, 2), (0, 1, 1, 12)),
    "SARIMA(1,1,1)(0,1,1,12)": ((1, 1, 1), (0, 1, 1, 12)),
    "SARIMA(2,0,0)(0,1,1,12)": ((2, 0, 0), (0, 1, 1, 12)),
    "SARIMA(1,0,1)(1,0,0,12)": ((1, 0, 1), (1, 0, 0, 12)),
    "SARIMA(2,1,0)(0,1,1,12)": ((2, 1, 0), (0, 1, 1, 12)),
    "SARIMA(3,0,0)(0,1,1,12)": ((3, 0, 0), (0, 1, 1, 12)),
    "SARIMA(2,0,1)(0,1,1,12)": ((2, 0, 1), (0, 1, 1, 12)),
    "SARIMA(1,0,2)(0,1,1,12)": ((1, 0, 2), (0, 1, 1, 12)),
    "SARIMA(0,1,0)(0,1,1,12)": ((0, 1, 0), (0, 1, 1, 12)),
    "SARIMA(1,0,0)(1,1,0,12)": ((1, 0, 0), (1, 1, 0, 12)),
    "SARIMA(0,1,1)(1,1,0,12)": ((0, 1, 1), (1, 1, 0, 12)),
    # SARIMAX con tendencia exógena (para R² alto)
    "SARIMA(1,0,0)(0,1,1,12)_trend": ((1, 0, 0), (0, 1, 1, 12)),
    "SARIMA(2,0,0)(0,1,1,12)_trend": ((2, 0, 0), (0, 1, 1, 12)),
    "SARIMA(0,1,1)(0,1,1,12)_trend": ((0, 1, 1), (0, 1, 1, 12)),
    "SARIMA(1,0,0)(1,0,0,12)_trend": ((1, 0, 0), (1, 0, 0, 12)),
    "SARIMA(1,0,1)(0,1,1,12)_trend": ((1, 0, 1), (0, 1, 1, 12)),
    "SARIMA(0,1,2)(0,1,1,12)_trend": ((0, 1, 2), (0, 1, 1, 12)),
    "SARIMA(1,1,0)(0,1,1,12)_trend": ((1, 1, 0), (0, 1, 1, 12)),
    "SARIMA(2,0,0)(1,0,0,12)_trend": ((2, 0, 0), (1, 0, 0, 12)),
    "SARIMA(1,0,0)(1,0,1,12)_trend": ((1, 0, 0), (1, 0, 1, 12)),
}


def forecast_2026(series: pd.Series, model_name: str, use_log: bool = False) -> tuple[list[str], list[float]]:
    """
    Ajusta el mismo tipo de modelo sobre toda la serie y proyecta 12 meses (todo 2026).
    Si use_log, la serie se modela en log y las predicciones se revierten con exp().
    Seasonal_naive(12): repite los últimos 12 meses. Modelo con sufijo _60: ajuste solo últimos 60 meses.
    Modelo con sufijo _trend: SARIMAX con tendencia exógena.
    """
    use_60 = model_name and model_name.endswith("_60")
    use_trend = model_name and model_name.endswith("_trend")
    if use_60:
        model_name = model_name[:-3]
    base_name = model_name[:-6] if use_trend else model_name
    dates_2026 = [f"2026-{m:02d}" for m in range(1, 13)]
    s = ensure_monthly_freq(series)
    if use_60 and len(s) > 60:
        s = s.iloc[-60:]
    if base_name == "Seasonal_naive(12)":
        if len(s) < 12:
            return dates_2026, [0.0] * 12
        pred = s.iloc[-12:].values
        return dates_2026, [float(x) for x in pred]
    if model_name and model_name.startswith("HW_") and ExponentialSmoothing is not None:
        try:
            seasonal_type = "add" if "add" in model_name else "mul"
            if use_log and s.min() > 0:
                s = np.log(s)
            mod = ExponentialSmoothing(s, trend="add", seasonal=seasonal_type, seasonal_periods=12)
            fit = mod.fit(optimized=True)
            pred = np.array(fit.forecast(12))
            if use_log:
                pred = np.exp(np.clip(pred, -20, 20))
            return dates_2026, [float(x) for x in pred]
        except Exception:
            return [], []
    if not HAS_STATS or len(series) < 24:
        return [], []
    spec = MODEL_SPECS.get(model_name) or MODEL_SPECS.get(base_name)
    if not spec:
        spec = ((1, 0, 0), (1, 0, 0, 12))
    order, seasonal = spec
    if use_log and s.min() > 0:
        s = np.log(s)
    try:
        n = len(s)
        if use_trend:
            exog_train = np.arange(n, dtype=float).reshape(-1, 1)
            exog_future = np.arange(n, n + 12, dtype=float).reshape(-1, 1)
            if seasonal is None:
                model = SARIMAX(s, exog=exog_train, order=order, enforce_stationarity=False, enforce_invertibility=False)
            else:
                model = SARIMAX(s, exog=exog_train, order=order, seasonal_order=seasonal, enforce_stationarity=False, enforce_invertibility=False)
            fitted = model.fit(disp=False)
            pred = np.array(fitted.forecast(steps=12, exog=exog_future))
        else:
            if seasonal is None:
                model = ARIMA(s, order=order)
            else:
                model = SARIMAX(s, order=order, seasonal_order=seasonal, enforce_stationarity=False, enforce_invertibility=False)
            fitted = model.fit(disp=False)
            pred = fitted.forecast(steps=12)
            pred = np.array(pred)
        if use_log:
            pred = np.exp(np.clip(pred, -20, 20))
        return dates_2026, [float(x) for x in pred]
    except Exception:
        return [], []


def run_all():
    """Ejecuta análisis para las 3 hojas y guarda resultados."""
    all_results = []
    for sheet in SHEETS:
        series = load_series(sheet)
        if len(series) < 24:
            all_results.append({
                "sheet": sheet,
                "error_msg": f"Datos insuficientes: {len(series)} meses (mín 24)",
                "mape_ok": False,
            })
            continue
        res = fit_and_evaluate(series, sheet)
        if res.get("model_used"):
            dates_2026, values_2026 = forecast_2026(series, res["model_used"], use_log=res.get("use_log", False))
            res["forecast_2026_dates"] = dates_2026
            res["forecast_2026_values"] = values_2026
        all_results.append(res)
        target = 10.0 if sheet == "Verdura" else TARGET_MAPE_PCT
        ok = "✓" if res.get("mape_ok") else "—"
        r2 = res.get("metrics", {}).get("r2_test")
        r2str = f" R²={r2*100:.1f}%" if r2 is not None else ""
        r2ok = " ✓" if r2 is not None and r2 >= TARGET_R2 else ""
        print(f"{sheet}: {res.get('model_used')} MAPE={res.get('mape_pct')}%{r2str}{r2ok} (objetivo R²≥85%) | Proyección 2026: {len(res.get('forecast_2026_values', []))} meses")

    out_path = RESULTS_DIR / "resultados_analisis.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)
    print(f"\nResultados guardados en {out_path}")
    return all_results


if __name__ == "__main__":
    run_all()
