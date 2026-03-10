"""
API principal - Plataforma de Analítica Predictiva CL Circular.
Data Upload + Forecast Engine.
"""
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, UploadFile, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.models.schemas import DataSummary, UploadResponse
from app.services.data_service import load_uploaded_file, summarize_dataframe
from app.services.forecast_service import (
    run_demand_projection,
    run_shrinkage_risk,
    run_thermal_alerts,
    run_corridor_scenarios,
)

app = FastAPI(
    title=settings.app_name,
    description="Carga de datos, proyecciones de demanda, riesgo de merma, alertas térmicas y escenarios por corredor.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = settings.data_upload_dir


@app.get("/")
def root():
    return {"app": settings.app_name, "docs": "/docs", "health": "/health"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/config")
def get_config():
    return {"corridors": settings.corridors, "sectors": settings.sectors}


# --- Carga de datos ---
@app.post("/api/upload", response_model=UploadResponse)
async def upload_data(file: UploadFile = File(...)):
    """Carga CSV o Excel con volúmenes, temperaturas, mermas, rutas, clientes por sector."""
    if not file.filename:
        raise HTTPException(400, "Nombre de archivo vacío")
    suffix = Path(file.filename).suffix.lower()
    if suffix not in (".csv", ".xlsx", ".xls"):
        raise HTTPException(400, "Solo se permiten archivos CSV o Excel")
    path = UPLOAD_DIR / file.filename
    content = await file.read()
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(400, f"Tamaño máximo {settings.max_upload_mb} MB")
    path.write_bytes(content)
    df, msg = load_uploaded_file(path)
    if df.empty:
        raise HTTPException(400, f"No se pudo leer el archivo: {msg}")
    summary = summarize_dataframe(df)
    return UploadResponse(
        filename=file.filename,
        rows=summary["total_registros"],
        columns=summary["columnas"],
        message=f"Cargados {summary['total_registros']} registros. Columnas: {', '.join(summary['columnas'][:10])}{'...' if len(summary['columnas'])>10 else ''}",
    )


@app.get("/api/datasets")
def list_datasets():
    """Lista archivos subidos."""
    if not UPLOAD_DIR.exists():
        return {"files": []}
    files = [f.name for f in UPLOAD_DIR.iterdir() if f.is_file() and f.suffix.lower() in (".csv", ".xlsx", ".xls")]
    return {"files": files}


@app.get("/api/data/summary", response_model=DataSummary)
def data_summary(filename: str = Query(..., description="Nombre del archivo cargado")):
    """Resumen del dataset (registros, columnas, rango fechas, sectores, corredores)."""
    path = UPLOAD_DIR / filename
    if not path.exists():
        raise HTTPException(404, "Archivo no encontrado")
    df, msg = load_uploaded_file(path)
    if df.empty:
        raise HTTPException(400, msg)
    s = summarize_dataframe(df)
    return DataSummary(**s)


# --- Motor de pronóstico ---
@app.get("/api/forecast/demand")
def forecast_demand(
    filename: str = Query(...),
    serie: str = Query("volumen"),
    corridor: Optional[str] = Query(None),
    sector: Optional[str] = Query(None),
    steps: int = Query(12, ge=1, le=24),
    seasonal_period: int = Query(12, ge=1, le=24),
):
    """Proyección de demanda logística (ARIMA/SARIMA)."""
    path = UPLOAD_DIR / filename
    if not path.exists():
        raise HTTPException(404, "Archivo no encontrado")
    return run_demand_projection(path, serie=serie, corridor=corridor, sector=sector, steps=steps, seasonal_period=seasonal_period)


@app.get("/api/forecast/shrinkage-risk")
def forecast_shrinkage_risk(
    filename: str = Query(...),
    sector: Optional[str] = Query(None),
    corridor: Optional[str] = Query(None),
    n_simulations: int = Query(5000, ge=1000, le=20000),
):
    """Estimación de riesgo de merma (Monte Carlo)."""
    path = UPLOAD_DIR / filename
    if not path.exists():
        raise HTTPException(404, "Archivo no encontrado")
    return run_shrinkage_risk(path, sector=sector, corridor=corridor, n_simulations=n_simulations)


@app.get("/api/forecast/thermal-alerts")
def get_thermal_alerts(
    filename: str = Query(...),
    temp_objetivo: float = Query(5.0),
    umbral_alto: float = Query(8.0),
    umbral_bajo: float = Query(2.0),
):
    """Alertas por desviaciones térmicas esperadas."""
    path = UPLOAD_DIR / filename
    if not path.exists():
        raise HTTPException(404, "Archivo no encontrado")
    return {"alerts": run_thermal_alerts(path, temp_objetivo=temp_objetivo, umbral_alto=umbral_alto, umbral_bajo=umbral_bajo)}


@app.get("/api/forecast/corridor-scenarios")
def get_corridor_scenarios(
    filename: str = Query(...),
    value_col: str = Query("volumen"),
    steps: int = Query(12, ge=1, le=24),
):
    """Escenarios de crecimiento por corredor (México–Texas–Florida)."""
    path = UPLOAD_DIR / filename
    if not path.exists():
        raise HTTPException(404, "Archivo no encontrado")
    return {"scenarios": run_corridor_scenarios(path, value_col=value_col, steps=steps)}
