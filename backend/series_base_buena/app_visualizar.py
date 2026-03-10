"""
Visualización de resultados — Base buena.xlsx
Solo lectura: mejor modelo por hoja (MAPE test < 7.5%), proyección 2026.
Sin controles de ajuste; los resultados se generan con analisis_series_tiempo.py.
"""
import json
import warnings
from pathlib import Path

import pandas as pd
import numpy as np
import streamlit as st

warnings.filterwarnings("ignore")

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent.parent
DATA_PATH = PROJECT_ROOT / "Base buena.xlsx"
RESULTS_DIR = BASE_DIR / "results"
RESULTS_FILE = RESULTS_DIR / "resultados_analisis.json"

SHEETS = ["Frutas", "Verdura", "Flores"]
VALUE_COL = "primaryValue"
TEST_MONTHS = 12


def load_series(sheet: str) -> pd.Series:
    df = pd.read_excel(DATA_PATH, sheet_name=sheet)
    df["fecha"] = pd.to_datetime(
        df["refYear"].astype(str) + "-" + df["refMonth"].astype(str) + "-01"
    )
    df = df.sort_values("fecha")
    s = df.set_index("fecha")[VALUE_COL].astype(float)
    return s[s > 0]


def load_saved_results():
    if not RESULTS_FILE.exists():
        return None
    with open(RESULTS_FILE, encoding="utf-8") as f:
        return json.load(f)


def main():
    st.set_page_config(page_title="Base buena - Series de tiempo", layout="wide")
    st.title("Análisis de series de tiempo — Base buena")
    st.caption("Mejor modelo por categoría (MAPE test < 7.5%) · Proyección 2026 · Solo visualización")

    if not DATA_PATH.exists():
        st.error(f"No se encontró el archivo: {DATA_PATH}")
        return

    sheet = st.sidebar.selectbox("Categoría", SHEETS, help="Selecciona la hoja a visualizar")
    results_list = load_saved_results()
    res = None
    if results_list:
        for r in results_list:
            if r.get("sheet") == sheet:
                res = r
                break

    series = load_series(sheet)
    n = len(series)
    test_months = res.get("test_months", TEST_MONTHS) if res else TEST_MONTHS
    train = series.iloc[:-test_months]
    test = series.iloc[-test_months:]

    st.sidebar.metric("Meses totales", n)
    st.sidebar.metric("Train", len(train))
    st.sidebar.metric("Test", len(test))

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Serie completa (primaryValue)")
        df_plot = series.reset_index()
        df_plot.columns = ["fecha", "valor"]
        st.line_chart(df_plot.set_index("fecha"))

    with col2:
        if res:
            st.subheader(f"Mejor modelo: {res.get('model_used', '—')}")
            st.metric("MAPE test", f"{res.get('mape_pct', '—')}%")
            st.caption("Selección por BIC (parsimonia). Objetivo MAPE < 7.5%" + (" ✓" if res.get("mape_ok") else " (mejor disponible)"))
            if sheet == "Verdura" and res.get("mape_pct") and res.get("mape_pct") > 12:
                st.caption("La serie de Verdura es más volátil; el modelo con diferenciación estacional (D=1) es el mejor disponible.")
            if res.get("assumptions"):
                with st.expander("Supuestos de series de tiempo"):
                    a = res["assumptions"]
                    if a.get("adf_pvalue") is not None:
                        st.write(f"**Estacionariedad (ADF):** p-value = {a['adf_pvalue']} → " + ("estacionaria ✓" if a.get("is_stationary") else "no estacionaria (se usan modelos con d/D)"))
                    if a.get("recommended_d") is not None:
                        st.write(f"**d recomendado:** {a['recommended_d']} (por ADF)")
                    if a.get("kpss_pvalue") is not None:
                        st.write(f"**KPSS:** p-value = {a['kpss_pvalue']} (H0: estacionaria)")
                    if a.get("seasonal_strength") is not None:
                        st.write(f"**Fuerza estacional:** {a['seasonal_strength']}")
                    if any(k.startswith("stl_") for k in a):
                        st.write("**STL:** tendencia, estacional, residual (descomposición)")
                        if a.get("stl_n_shocks_2std") is not None:
                            st.caption(f"Residuos >2σ: {a['stl_n_shocks_2std']} observaciones")
                    if any(k.startswith("acf_lag") for k in a):
                        st.caption("ACF en lags 1, 12, 24 (picos periódicos → SARIMA)")
                    if a.get("suggested_p") is not None:
                        st.caption(f"ACF/PACF sugerido: p≤{a['suggested_p']}, q≤{a.get('suggested_q', '—')} (parsimonioso)")
                    if res.get("use_log"):
                        st.write("**Transformación:** log (varianza estabilizada)")
            if res.get("residual_diagnostics"):
                with st.expander("Diagnóstico de residuos (Paso 9)"):
                    rd = res["residual_diagnostics"]
                    if rd.get("ljungbox_pvalue") is not None:
                        st.write(f"**Ljung-Box (autocorrelación):** p-value = {rd['ljungbox_pvalue']} → " + ("residuos no autocorrelacionados ✓" if rd["ljungbox_pvalue"] > 0.05 else "posible autocorrelación en residuos"))
                    if rd.get("jarque_bera_pvalue") is not None:
                        st.write(f"**Jarque-Bera (normalidad):** p-value = {rd['jarque_bera_pvalue']} → " + ("no se rechaza normalidad ✓" if rd["jarque_bera_pvalue"] > 0.05 else "residuos posiblemente no normales"))
                    if rd.get("arch_pvalue") is not None:
                        st.write(f"**ARCH (homocedasticidad):** p-value = {rd['arch_pvalue']} → " + ("no se rechaza homocedasticidad ✓" if rd["arch_pvalue"] > 0.05 else "posible heterocedasticidad"))
            if res.get("variable_selection"):
                with st.expander("Selección de variables (Paso 6: correlación, VIF, colinealidad)"):
                    vs = res["variable_selection"]
                    st.write(f"**Excluidas:** {vs.get('excluded', [])} (target, fuga o colinealidad)")
                    st.write(f"**Exógenas seleccionadas (máx 3–5):** {vs.get('selected_exog', []) or 'Ninguna (modelo univariante)'}")
                    if vs.get("vif"):
                        st.write("**VIF:** " + ", ".join(f"{k}={v}" for k, v in vs["vif"].items()))
                    if vs.get("correlation_with_target"):
                        st.caption("Correlación con primaryValue: " + ", ".join(f"{k}={v}" for k, v in list(vs["correlation_with_target"].items())[:8]))
        else:
            st.subheader("Resultados")
            st.info("Ejecuta desde terminal: python series_base_buena/analisis_series_tiempo.py")

    st.subheader("Train vs Test vs Predicción")
    chart_df = pd.DataFrame(index=series.index)
    chart_df["Histórico"] = series
    chart_df.loc[test.index, "Test (real)"] = test
    if res and res.get("predictions"):
        pred = pd.Series(res["predictions"], index=test.index)
        chart_df["Predicción"] = pred
    chart_df = chart_df.dropna(how="all")
    st.line_chart(chart_df)

    # Tabla test vs pred
    if res and res.get("predictions") and res.get("test_dates"):
        st.subheader("Test: real vs predicción")
        tab = pd.DataFrame({
            "Fecha": res["test_dates"],
            "Real": res["test_values"],
            "Predicción": [round(x, 0) for x in res["predictions"]],
        })
        tab["Error %"] = (np.abs(tab["Real"] - tab["Predicción"]) / tab["Real"] * 100).round(2)
        st.dataframe(tab, use_container_width=True)

    # ---------- Proyección 2026 ----------
    st.divider()
    st.subheader("📅 Proyección 2026")
    if res and res.get("forecast_2026_dates") and res.get("forecast_2026_values"):
        dates_2026 = res["forecast_2026_dates"]
        values_2026 = res["forecast_2026_values"]
        total_2026 = sum(values_2026)
        # Total 2025 (test) para comparar
        total_2025 = sum(res["test_values"]) if res.get("test_values") else None
        pct_vs_2025 = ((total_2026 - total_2025) / total_2025 * 100) if total_2025 and total_2025 > 0 else None

        # Métricas claras
        c1, c2, c3 = st.columns(3)
        with c1:
            st.metric("Total proyectado 2026", f"${total_2026/1e9:.2f} MMM USD", help="Miles de millones de dólares (billions)")
        with c2:
            if pct_vs_2025 is not None:
                st.metric("vs 2025 (total año)", f"{pct_vs_2025:+.1f}%", help="Crecimiento proyectado respecto al total 2025")
            else:
                st.metric("vs 2025", "—", help="Comparación con año anterior")
        with c3:
            st.metric("Modelo usado", res.get("model_used", "—"), help="Mismo modelo, ajustado con todos los datos hasta 2025")

        # Gráfico: últimos 2 años real + 2026 proyectado (interactivo y fácil de leer)
        st.caption("Gráfico: histórico reciente (real) vs proyección 2026")
        ultimos_24 = series.iloc[-24:] if len(series) >= 24 else series
        idx_real = ultimos_24.index
        idx_proy = pd.to_datetime([f"{d}-01" for d in dates_2026])
        df_plot_2026 = pd.DataFrame(index=list(idx_real) + list(idx_proy))
        df_plot_2026["Real (histórico)"] = list(ultimos_24.values) + [np.nan] * 12
        df_plot_2026["Proyección 2026"] = [np.nan] * len(idx_real) + values_2026
        df_plot_2026 = df_plot_2026.sort_index()
        st.line_chart(df_plot_2026)

        # Tabla mensual 2026 (fácil de entender)
        st.caption("Desglose por mes — 2026")
        meses_nombre = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
        tab_2026 = pd.DataFrame({
            "Mes": meses_nombre,
            "Fecha": dates_2026,
            "Valor (USD)": [round(v, 0) for v in values_2026],
            "Valor (MM USD)": [round(v / 1e6, 2) for v in values_2026],
        })
        st.dataframe(tab_2026, use_container_width=True, hide_index=True)

        with st.expander("¿Cómo se obtuvo la proyección 2026?"):
            st.write("Se reajustó el mismo modelo (ej. SARIMA) usando **todos** los datos disponibles hasta diciembre 2025. Con ese modelo se proyectaron los 12 meses de 2026. Es la misma lógica que en el test, pero mirando hacia adelante.")
    else:
        st.info("Ejecuta analisis_series_tiempo.py para generar la proyección 2026.")

    st.divider()
    # Recuadro: métricas típicas del análisis ARIMA/SARIMA
    if res and res.get("metrics"):
        st.subheader("Métricas del modelo (ARIMA/SARIMA)")
        m = res["metrics"]
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            if "mape" in m:
                st.metric("MAPE (%)", f"{m['mape']:.2f}", help="Error porcentaje absoluto medio en test")
            if "r2_test" in m and m["r2_test"] is not None:
                st.metric("R² (test)", f"{m['r2_test']:.4f}", help="Pseudo R² en periodo de test")
        with col2:
            if "rmse" in m:
                st.metric("RMSE", f"{m['rmse']:,.0f}", help="Raíz del error cuadrático medio en test")
            if "mae" in m:
                st.metric("MAE", f"{m['mae']:,.0f}", help="Error absoluto medio en test")
        with col3:
            if "aic" in m:
                st.metric("AIC", f"{m['aic']}", help="Criterio de información de Akaike (ajuste del modelo)")
            if "bic" in m:
                st.metric("BIC", f"{m['bic']}", help="Criterio de información bayesiano")
        with col4:
            if "log_likelihood" in m:
                st.metric("Log-verosimilitud", f"{m['log_likelihood']}", help="Log-likelihood del modelo ajustado")
            if "hqic" in m and m.get("hqic") is not None:
                st.metric("HQIC", f"{m['hqic']}", help="Criterio de Hannan-Quinn")
        st.caption("Métricas estándar del análisis ARIMA/SARIMA en Python (statsmodels): error en test y criterios de información del ajuste.")

    st.divider()
    st.caption("Datos: Base buena.xlsx · variable primaryValue · Resultados fijos (sin ajustes en la app)")


if __name__ == "__main__":
    main()
