const BASE = ''

export type UploadResponse = { filename: string; rows: number; columns: string[]; message: string }
export type DataSummary = { total_registros: number; columnas: string[]; rango_fechas?: [string, string]; sectores: string[]; corredores: string[] }
export type ForecastPoint = { fecha: string; valor: number; limite_inferior?: number; limite_superior?: number }
export type DemandProjection = { serie: string; corridor?: string; sector?: string; puntos: ForecastPoint[]; metrica: string; error?: string }
export type ShrinkageRiskResult = { riesgo_esperado_pct: number; intervalo_confianza_90: [number, number]; percentiles: number[]; sector?: string; corridor?: string }
export type ThermalAlertItem = { fecha: string; desviacion_c: number; umbral: number; severidad: string; mensaje: string }
export type CorridorScenarioItem = { corridor: string; crecimiento_esperado_pct: number; intervalo: [number, number]; demanda_proyectada: ForecastPoint[] }

async function fetchApi<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, { ...options, headers: { ...(options?.headers as object) } })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || res.statusText)
  }
  return res.json()
}

export async function uploadFile(file: File): Promise<UploadResponse> {
  const form = new FormData()
  form.append('file', file)
  const res = await fetch(BASE + '/api/upload', { method: 'POST', body: form })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || res.statusText)
  }
  return res.json()
}

export async function listDatasets(): Promise<{ files: string[] }> {
  return fetchApi('/api/datasets')
}

export async function getDataSummary(filename: string): Promise<DataSummary> {
  return fetchApi(`/api/data/summary?filename=${encodeURIComponent(filename)}`)
}

export async function getDemandForecast(
  filename: string,
  opts?: { serie?: string; corridor?: string; sector?: string; steps?: number }
): Promise<DemandProjection> {
  const params = new URLSearchParams({ filename })
  if (opts?.serie) params.set('serie', opts.serie)
  if (opts?.corridor) params.set('corridor', opts.corridor)
  if (opts?.sector) params.set('sector', opts.sector)
  if (opts?.steps) params.set('steps', String(opts.steps))
  return fetchApi(`/api/forecast/demand?${params}`)
}

export async function getShrinkageRisk(
  filename: string,
  opts?: { sector?: string; corridor?: string }
): Promise<ShrinkageRiskResult> {
  const params = new URLSearchParams({ filename })
  if (opts?.sector) params.set('sector', opts.sector)
  if (opts?.corridor) params.set('corridor', opts.corridor)
  return fetchApi(`/api/forecast/shrinkage-risk?${params}`)
}

export async function getThermalAlerts(
  filename: string,
  opts?: { temp_objetivo?: number; umbral_alto?: number; umbral_bajo?: number }
): Promise<{ alerts: ThermalAlertItem[] }> {
  const params = new URLSearchParams({ filename })
  if (opts?.temp_objetivo != null) params.set('temp_objetivo', String(opts.temp_objetivo))
  if (opts?.umbral_alto != null) params.set('umbral_alto', String(opts.umbral_alto))
  if (opts?.umbral_bajo != null) params.set('umbral_bajo', String(opts.umbral_bajo))
  return fetchApi(`/api/forecast/thermal-alerts?${params}`)
}

export async function getCorridorScenarios(
  filename: string,
  opts?: { value_col?: string; steps?: number }
): Promise<{ scenarios: CorridorScenarioItem[] }> {
  const params = new URLSearchParams({ filename })
  if (opts?.value_col) params.set('value_col', opts.value_col)
  if (opts?.steps) params.set('steps', String(opts.steps))
  return fetchApi(`/api/forecast/corridor-scenarios?${params}`)
}

export async function getConfig(): Promise<{ corridors: string[]; sectors: string[] }> {
  return fetchApi('/config')
}
