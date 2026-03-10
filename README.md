# CL Circular — Plataforma de Analítica Predictiva

Dashboard interactivo para **carga de datos** y **motor de proyección** (series de tiempo, regresión multivariada, Monte Carlo). Permite a CL Circular cargar bases de datos de volúmenes, tiempos de tránsito, temperaturas, mermas, incidencias, rutas y clientes por sector (frutas, verduras, flores) y obtener:

- **Proyecciones de demanda logística** (ARIMA/SARIMA, estacionalidad agrícola)
- **Estimaciones de riesgo de merma** (Monte Carlo)
- **Alertas por desviaciones térmicas**
- **Escenarios de crecimiento por corredor** (México–Texas–Florida)

## Requisitos

- Python 3.10+
- Node.js 18+

## Instalación y ejecución

### Backend (API + motor de pronóstico)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API disponible en: **http://127.0.0.1:8000**  
Documentación: **http://127.0.0.1:8000/docs**

### Datos de ejemplo

```bash
cd backend
python scripts/generate_sample_data.py
```

Genera en `backend/data/uploads/`:

- `volumenes_corredores.csv` — volúmenes por fecha, corredor, sector
- `temperaturas_rutas.csv` — temperaturas con desviaciones para alertas
- `mermas_sector_corredor.csv` — mermas (%) por sector/corredor

### Frontend (dashboard)

```bash
cd frontend
npm install
npm run dev
```

Dashboard en: **http://localhost:5173** (el proxy apunta la API a `http://127.0.0.1:8000`).

## Uso

1. **Carga de datos**: En “Carga de datos” sube un CSV o Excel. Columnas sugeridas:
   - **Volúmenes**: `fecha`, `volumen`, `corredor`, `sector`, `ruta`
   - **Temperaturas**: `fecha`, `temperatura_c` (o `temperatura`), `ruta`
   - **Mermas**: `fecha`, `merma_pct`, `sector`, `corredor`, `volumen`

2. **Demanda logística**: Elige archivo, serie (ej. `volumen`), opcionalmente corredor/sector y meses. Se usa ARIMA/SARIMA con estacionalidad (p. ej. 12 meses).

3. **Riesgo de merma**: Archivo con `merma_pct`, opcionalmente sector/corredor. Resultado: riesgo esperado, IC 90% y percentiles (Monte Carlo).

4. **Alertas térmicas**: Archivo con `fecha` y `temperatura_c`. Configura temperatura objetivo y umbrales; se listan desviaciones por severidad.

5. **Escenarios por corredor**: Mismo archivo de volúmenes con columna `corredor`. Proyección por México, Texas y Florida con crecimiento esperado e intervalo.

## Estructura del proyecto

```
CL Circular/
├── backend/
│   ├── app/
│   │   ├── config.py          # Configuración (corredores, sectores, rutas)
│   │   ├── main.py            # FastAPI: upload, forecast endpoints
│   │   ├── models/schemas.py  # Esquemas Pydantic
│   │   ├── forecast/
│   │   │   └── engine.py      # ARIMA/SARIMA, regresión multivariada, Monte Carlo, alertas térmicas
│   │   └── services/
│   │       ├── data_service.py    # Carga y resumen de archivos
│   │       └── forecast_service.py # Orquestación del motor de pronóstico
│   ├── data/uploads/          # Archivos subidos (creado al subir)
│   ├── scripts/generate_sample_data.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/client.ts      # Cliente API
│   │   ├── components/Layout.tsx
│   │   ├── pages/             # DataUpload, DemandForecast, ShrinkageRisk, ThermalAlerts, CorridorScenarios
│   │   ├── App.tsx
│   │   └── main.tsx
│   └── package.json
└── README.md
```

## Modelos utilizados

- **Series de tiempo**: ARIMA/SARIMA (statsmodels) para estacionalidad agrícola; fallback a tendencia simple si hay pocos datos o error.
- **Regresión multivariada**: Ridge sobre variables numéricas (volumen vs temperatura, retrasos, tipo de cliente) para proyecciones alternativas (incluido en el motor, expuesto vía API bajo demanda).
- **Monte Carlo**: Simulaciones normales sobre historial de merma para riesgo esperado e intervalos de confianza.
- **Alertas térmicas**: Desviación respecto a temperatura objetivo y umbrales configurables (baja/media/alta).

Con esto la plataforma permite anticipar picos estacionales, dimensionar sensores, estimar expansión por corredor y cuantificar reducción potencial de pérdidas.
