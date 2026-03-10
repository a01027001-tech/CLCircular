import { useState, useEffect } from 'react'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { getCorridorScenarios, listDatasets } from '../api/client'
import type { CorridorScenarioItem } from '../api/client'

export default function CorridorScenarios() {
  const [files, setFiles] = useState<string[]>([])
  const [filename, setFilename] = useState('')
  const [valueCol, setValueCol] = useState('volumen')
  const [steps, setSteps] = useState(12)
  const [scenarios, setScenarios] = useState<CorridorScenarioItem[]>([])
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
      const res = await getCorridorScenarios(filename, { value_col: valueCol, steps })
      setScenarios(res.scenarios)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error')
    } finally {
      setLoading(false)
    }
  }

  const colors: Record<string, string> = { Mexico: 'var(--accent)', Texas: 'var(--info)', Florida: 'var(--warning)' }
  const allDates = scenarios.flatMap(s => s.demanda_proyectada.map(p => p.fecha.slice(0, 7)))
  const uniqDates = [...new Set(allDates)].sort()
  const chartData = uniqDates.map(fecha => {
    const point: Record<string, number | string> = { fecha }
    scenarios.forEach(s => {
      const p = s.demanda_proyectada.find(d => d.fecha.slice(0, 7) === fecha)
      point[s.corridor] = p ? p.valor : 0
    })
    return point
  })

  return (
    <div>
      <h1 style={{ marginBottom: '0.5rem' }}>Escenarios por corredor</h1>
      <p style={{ color: 'var(--text-muted)', marginBottom: '1.5rem' }}>
        Crecimiento proyectado para México, Texas y Florida. Dimensiona expansión territorial y demanda por corredor.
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
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Columna valor</span>
          <input value={valueCol} onChange={e => setValueCol(e.target.value)} style={{ padding: '0.5rem 0.75rem', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', width: 120 }} />
        </label>
        <label style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Meses</span>
          <input type="number" min={1} max={24} value={steps} onChange={e => setSteps(Number(e.target.value))} style={{ padding: '0.5rem 0.75rem', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', width: 70 }} />
        </label>
        <button onClick={run} disabled={!filename || loading} style={{ padding: '0.5rem 1.25rem', background: 'var(--accent)', color: 'var(--bg)', border: 'none', borderRadius: 'var(--radius)', fontWeight: 600 }}>Calcular escenarios</button>
      </div>

      {error && <p style={{ color: 'var(--danger)', marginBottom: '1rem' }}>{error}</p>}

      {scenarios.length > 0 && (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: '1rem', marginBottom: '1.5rem' }}>
            {scenarios.map(s => (
              <div key={s.corridor} style={{ background: 'var(--surface)', padding: '1.25rem', borderRadius: 'var(--radius)', border: '1px solid var(--border)', borderLeftWidth: 4, borderLeftColor: colors[s.corridor] || 'var(--accent)' }}>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>{s.corridor}</div>
                <div style={{ fontSize: '1.5rem', fontWeight: 700, color: colors[s.corridor] || 'var(--accent)' }}>{s.crecimiento_esperado_pct.toFixed(1)}%</div>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>Intervalo: {s.intervalo[0].toFixed(0)} — {s.intervalo[1].toFixed(0)}</div>
              </div>
            ))}
          </div>
          {chartData.length > 0 && (
            <div style={{ background: 'var(--surface)', borderRadius: 'var(--radius)', padding: '1.25rem', height: 360 }}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData} margin={{ top: 10, right: 20, left: 10, bottom: 10 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="fecha" stroke="var(--text-muted)" fontSize={11} />
                  <YAxis stroke="var(--text-muted)" fontSize={11} />
                  <Tooltip contentStyle={{ background: 'var(--surface-hover)', border: '1px solid var(--border)', borderRadius: 'var(--radius)' }} />
                  <Legend />
                  {scenarios.map(s => (
                    <Line key={s.corridor} type="monotone" dataKey={s.corridor} stroke={colors[s.corridor] || 'var(--accent)'} strokeWidth={2} dot={{ r: 3 }} name={s.corridor} />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </>
      )}
    </div>
  )
}
