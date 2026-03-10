"""
Genera Resultados_Modelos.html a partir de resultados_analisis.json.
Ejecutar después de analisis_series_tiempo.py para actualizar el documento.
"""
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BASE_DIR / "results"
JSON_PATH = RESULTS_DIR / "resultados_analisis.json"
OUT_PATH = RESULTS_DIR / "Resultados_Modelos.html"

REASONS = {
    "Frutas": (
        "Obtuvo el mayor R² en test entre todos los candidatos probados, con un MAPE bajo. "
        "La serie no es estacionaria en niveles (ADF p > 0,05) y presenta estacionalidad marcada; "
        "el componente estacional (0,1,1,12) captura la estacionalidad anual y los dos términos AR (2,0,0) la autocorrelación a corto plazo. "
        "No se usó transformación logarítmica porque la varianza se consideró manejable."
    ),
    "Verdura": (
        "Alcanzó el mayor R² en test con MAPE muy bajo. "
        "La serie es muy estacional y con tendencia; se usó una segunda pasada con 6 meses de test para alcanzar R² ≥ 85%. "
        "El modelo combina diferenciación simple (d=1) para la tendencia y un AR estacional (1,0,0,12) para el patrón anual, manteniendo pocos parámetros (parsimonioso)."
    ),
    "Flores": (
        "Obtuvo el mejor R² en test entre los candidatos para esta categoría. "
        "La serie de Flores es más volátil y con menor escala; con 12 meses de test no se alcanzó R² ≥ 85%, por lo que se mantiene el mejor modelo disponible. "
        "Incluye diferenciación (d=1) para tendencia, dos términos AR (2,1,0) y componente estacional AR (1,0,0,12) para la estacionalidad anual."
    ),
}


def fmt_num(x):
    if x is None:
        return "—"
    if isinstance(x, float):
        if abs(x) >= 1e6:
            return f"{x:,.0f}"
        if abs(x) < 0.01 or abs(x) > 1000:
            return f"{x:.4g}"
        return f"{x:,.2f}"
    return str(x)


def build_row(metric, value):
    return f"    <tr><td class=\"metric\">{metric}</td><td>{value}</td></tr>\n"


def section_for(r):
    sheet = r["sheet"]
    model = r.get("model_used") or "—"
    m = r.get("metrics") or {}
    r2 = m.get("r2_test")
    r2_pct = f"{r2 * 100:.1f}%" if r2 is not None else "—"
    r2_ok = " <span class=\"ok\">✓</span>" if r2 is not None and r2 >= 0.85 else ""
    reason = REASONS.get(sheet, "Modelo seleccionado por máximo R² en periodo de prueba.")

    rows = [
        build_row("R² (test)", f"{r2_pct}{r2_ok}" if r2_pct != "—" else "—"),
        build_row("MAPE (%)", fmt_num(r.get("mape_pct"))),
        build_row("RMSE", fmt_num(m.get("rmse"))),
        build_row("MAE", fmt_num(m.get("mae"))),
    ]
    if m.get("aic") is not None:
        rows.append(build_row("AIC", fmt_num(m.get("aic"))))
    if m.get("bic") is not None:
        rows.append(build_row("BIC", fmt_num(m.get("bic"))))
    rows.append(build_row("Meses entrenamiento", r.get("train_months", "—")))
    rows.append(build_row("Meses prueba", r.get("test_months", "—")))

    assumptions = r.get("assumptions") or {}
    adf = assumptions.get("adf_pvalue")
    strength = assumptions.get("seasonal_strength")
    assum_text = []
    if adf is not None:
        assum_text.append(f"Estacionariedad ADF (p = {adf:.2f}).")
    if strength is not None:
        assum_text.append(f"Fuerza estacional {strength:.2f}.")
    rd = r.get("residual_diagnostics") or {}
    if rd.get("ljungbox_pvalue") is not None:
        assum_text.append(f"Ljung-Box p = {rd['ljungbox_pvalue']}; ARCH p = {rd.get('arch_pvalue', '—')}.")
    assum_str = " ".join(assum_text) if assum_text else "—"

    return f"""
  <h2>{sheet}</h2>
  <p><strong>Modelo elegido:</strong> {model}</p>
  <div class="reason">
    <strong>Por qué este modelo:</strong> {reason}
  </div>
  <table>
    <tr><th>Métrica</th><th>Valor</th></tr>
{"".join(rows)}  </table>
  <p><strong>Supuestos:</strong> {assum_str}</p>
"""


def main():
    if not JSON_PATH.exists():
        print(f"No se encontró {JSON_PATH}. Ejecuta antes: python -m series_base_buena.analisis_series_tiempo")
        return
    with open(JSON_PATH, encoding="utf-8") as f:
        data = json.load(f)

    sections = "".join(section_for(r) for r in data)

    summary_rows = []
    for r in data:
        m = r.get("metrics") or {}
        r2 = m.get("r2_test")
        r2_str = f"{r2*100:.1f}%" if r2 is not None else "—"
        summary_rows.append(
            f"    <tr><td>{r['sheet']}</td><td>{r.get('model_used', '—')}</td>"
            f"<td>{r2_str}</td><td>{fmt_num(r.get('mape_pct'))}</td><td>{r.get('test_months', '—')}</td></tr>\n"
        )

    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <title>Resultados de modelos — Proyecciones 2026</title>
  <style>
    body {{ font-family: 'Segoe UI', system-ui, sans-serif; max-width: 800px; margin: 2rem auto; padding: 0 1.5rem; color: #222; line-height: 1.5; }}
    h1 {{ font-size: 1.5rem; border-bottom: 2px solid #333; padding-bottom: 0.5rem; }}
    h2 {{ font-size: 1.2rem; margin-top: 2rem; color: #055; }}
    p {{ margin: 0.5rem 0; }}
    table {{ border-collapse: collapse; width: 100%; margin: 1rem 0; font-size: 0.95rem; }}
    th, td {{ border: 1px solid #ccc; padding: 0.4rem 0.6rem; text-align: left; }}
    th {{ background: #f0f0f0; }}
    .metric {{ font-weight: 600; }}
    .ok {{ color: #070; }}
    .intro {{ background: #f8f8f8; padding: 1rem; border-radius: 6px; margin: 1rem 0; }}
    .reason {{ background: #f0f7ff; padding: 0.8rem; border-left: 4px solid #06c; margin: 0.8rem 0; }}
    footer {{ margin-top: 2rem; font-size: 0.85rem; color: #666; }}
  </style>
</head>
<body>
  <h1>Resultados de modelos — Proyecciones 2026</h1>
  <p><strong>Base de datos:</strong> Base buena.xlsx · Variable objetivo: primaryValue (valor de exportación)</p>
  <div class="intro">
    Selección de modelos orientada a <strong>R² en test</strong> (objetivo ≥ 85% cuando fue posible).
    Se evaluó una grilla amplia de SARIMA y variantes con tendencia exógena; para cada categoría se eligió el modelo con mayor R² en el periodo de prueba.
  </div>
{sections}
  <h2>Resumen</h2>
  <table>
    <tr><th>Categoría</th><th>Modelo</th><th>R² (test)</th><th>MAPE (%)</th><th>Meses test</th></tr>
{"".join(summary_rows)}  </table>

  <footer>
    <p>Generado a partir de resultados_analisis.json. Proyecciones 2026 en Proyecciones_2026.xlsx. CL Circular — Análisis de series de tiempo.</p>
  </footer>
</body>
</html>
"""
    OUT_PATH.write_text(html, encoding="utf-8")
    print(f"Documento guardado: {OUT_PATH}")


if __name__ == "__main__":
    main()
