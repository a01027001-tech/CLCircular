"""Esquemas Pydantic para validación de datos cargados y respuestas API."""
from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Sector(str, Enum):
    frutas = "frutas"
    verduras = "verduras"
    flores = "flores"


class Corridor(str, Enum):
    mexico = "Mexico"
    texas = "Texas"
    florida = "Florida"


# --- Respuestas de pronóstico ---
class ForecastPoint(BaseModel):
    fecha: str
    valor: float
    limite_inferior: Optional[float] = None
    limite_superior: Optional[float] = None


class DemandProjection(BaseModel):
    serie: str  # volumen, viajes, etc.
    corridor: Optional[str] = None
    sector: Optional[str] = None
    puntos: list[ForecastPoint]
    metrica: str = "demanda_logistica"


class ShrinkageRisk(BaseModel):
    sector: Optional[str] = None
    corridor: Optional[str] = None
    riesgo_esperado_pct: float
    intervalo_confianza_90: tuple[float, float]
    escenarios_monte_carlo: list[float]  # percentiles


class ThermalAlert(BaseModel):
    fecha: str
    desviacion_c: float
    umbral: float
    severidad: str  # baja, media, alta
    mensaje: str


class CorridorScenario(BaseModel):
    corridor: str
    crecimiento_esperado_pct: float
    intervalo: tuple[float, float]
    demanda_proyectada: list[ForecastPoint]


# --- Carga de datos ---
class UploadResponse(BaseModel):
    filename: str
    rows: int
    columns: list[str]
    message: str


class DataSummary(BaseModel):
    total_registros: int
    columnas: list[str]
    rango_fechas: Optional[tuple[str, str]] = None
    sectores: list[str] = []
    corredores: list[str] = []
