import { useState, useEffect } from 'react'
import { AlertTriangle } from 'lucide-react'
import { getThermalAlerts, listDatasets } from '../api/client'
import type { ThermalAlertItem } from '../api/client'

export default function ThermalAlerts() {
  const [files, setFiles] = useState<string[]>([])
  const [filename, setFilename] = useState('')
  const [tempObjetivo, setTempObjetivo] = useState(5)
  const [umbralAlto, setUmbralAlto] = useState(8)
  const [umbralBajo, setUmbralBajo] = useState(2)
  const [alerts, setAlerts] = useState<ThermalAlertItem[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    listDatasets().then(r => setFiles(r.files))
  }, [])

  const run = async () => {
    if (!filename) return
    setError(null)
    setLoading(true)
    try {
      const res = await getThermalAlerts(filename, { temp_objetivo: tempObjetivo, umbral_alto: umbralAlto, umbral_bajo: umbralBajo })
      setAlerts(res.alerts)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error')
    } finally {
      setLoading(false)
    }
  }

  const severityColor = (s: string) => (s === 'alta' ? 'var(--danger)' : s === 'media' ? 'var(--warning)' : 'var(--text-muted)')

  return (
    <div>
      <h1 style={{ marginBottom: '0.5rem' }}>Alertas por desviaciones térmicas</h1>
      <p style={{ color: 'var(--text-muted)', marginBottom: '1.5rem' }}>
        Desviaciones de temperatura respecto al objetivo. Use un archivo con columnas <code>fecha</code> y <code>temperatura_c</code> (o <code>temperatura</code>).
      </p>

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1rem', marginBottom: '1.5rem', alignItems: 'flex-end' }}>
        <label style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Archivo</span>
          <select value={filename} onChange={e => setFilename(e.target.value)} style={{ padding: '0.5rem 0.75rem', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', minWidth: 220 }}>
            <option value="">Seleccionar...</option>
            {files.map(f => <option key={f} value={f}>{f}</option>)}
          </select>
        </label>
        <label style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Temp. objetivo (°C)</span>
          <input type="number" step={0.5} value={tempObjetivo} onChange={e => setTempObjetivo(Number(e.target.value))} style={{ padding: '0.5rem 0.75rem', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', width: 90 }} />
        </label>
        <label style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Umbral alto (°C)</span>
          <input type="number" step={0.5} value={umbralAlto} onChange={e => setUmbralAlto(Number(e.target.value))} style={{ padding: '0.5rem 0.75rem', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', width: 90 }} />
        </label>
        <label style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Umbral bajo (°C)</span>
          <input type="number" step={0.5} value={umbralBajo} onChange={e => setUmbralBajo(Number(e.target.value))} style={{ padding: '0.5rem 0.75rem', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', width: 90 }} />
        </label>
        <button onClick={run} disabled={!filename || loading} style={{ padding: '0.5rem 1.25rem', background: 'var(--accent)', color: 'var(--bg)', border: 'none', borderRadius: 'var(--radius)', fontWeight: 600 }}>Obtener alertas</button>
      </div>

      {error && <p style={{ color: 'var(--danger)', marginBottom: '1rem' }}>{error}</p>}

      {alerts.length === 0 && !loading && filename && !error && <p style={{ color: 'var(--text-muted)' }}>No se encontraron alertas con los umbrales actuales, o el archivo no tiene datos de temperatura.</p>}
      {alerts.length > 0 && (
        <div style={{ background: 'var(--surface)', borderRadius: 'var(--radius)', border: '1px solid var(--border)', overflow: 'hidden' }}>
          <div style={{ padding: '0.75rem 1rem', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <AlertTriangle size={18} color="var(--warning)" />
            <span>{alerts.length} alerta(s) térmica(s)</span>
          </div>
          <ul style={{ margin: 0, padding: 0, listStyle: 'none', maxHeight: 400, overflow: 'auto' }}>
            {alerts.map((a, i) => (
              <li key={i} style={{ padding: '0.75rem 1rem', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
                <span style={{ color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', fontSize: '0.85rem' }}>{a.fecha}</span>
                <span style={{ color: severityColor(a.severidad), fontWeight: 600, textTransform: 'capitalize' }}>{a.severidad}</span>
                <span style={{ color: 'var(--text)' }}>{a.desviacion_c > 0 ? '+' : ''}{a.desviacion_c.toFixed(1)}°C</span>
                <span style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>{a.mensaje}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
