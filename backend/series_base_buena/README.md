# Series de tiempo — Base buena

- **Datos:** `Base buena.xlsx` (en la raíz del proyecto CL Circular): 3 hojas (Frutas, Verdura, Flores), serie mensual por `primaryValue` (export value).
- **Split:** últimos 12 meses = test, el resto = train.
- **Modelo:** el más simple que cumpla MAPE < 10%: ARIMA(1,0,1) o SARIMA(1,0,0)(1,0,0,12) o SARIMA(1,0,1)(1,0,1,12).

## 1. Ejecutar análisis (genera resultados)

Desde la raíz del proyecto o desde `backend`:

```bash
cd backend
.venv/bin/pip install -r series_base_buena/requirements.txt   # si falta streamlit/statsmodels
.venv/bin/python series_base_buena/analisis_series_tiempo.py
```

Resultados en `backend/series_base_buena/results/resultados_analisis.json`.

## 2. Visualizar en localhost

```bash
cd backend
.venv/bin/streamlit run series_base_buena/app_visualizar.py --server.port 8501
```

Abre **http://localhost:8501**

- Selector de hoja (Frutas, Verdura, Flores).
- Slider de meses de test (para ver train/test; el modelo guardado es con 12 meses).
- Gráficos: serie completa, train vs test vs predicción, tabla real vs predicción.
- Botón "Re-ejecutar análisis" para volver a correr el script y actualizar resultados.
