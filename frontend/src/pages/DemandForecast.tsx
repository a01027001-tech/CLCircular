import { useState, useEffect } from 'react'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { getDemandForecast, listDatasets, getConfig } from '../api/client'
import type { DemandProjection } from '../api/client'

export default function DemandForecast() {
  const [files, setFiles] = useState<string[]>([])
  const [config, setConfig] = useState<{ corridors: string[]; sectors: string[] }>({ corridors: [], sectors: [] })
  const [filename, setFilename] = useState('')
  const [serie, setSerie] = useState('volumen')
  const [corridor, setCorridor] = useState('')
  const [sector, setSector] = useState('')
  const [steps, setSteps] = useState(12)
  const [data, setData] = useState<DemandProjection | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    listDatasets().then(r => setFiles(r.files))
    getConfig().then(setConfig)
  }, [])

  const run = async () => {
    if (!filename) return
    setError(null)
    setLoading(true)
    try {
      const res = await getDemandForecast(filename, { serie, corridor: corridor || undefined, sector: sector || undefined, steps })
      setData(res)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error')
    } finally {
      setLoading(false)
    }
  }

  const chartData = data?.puntos?.map(p => ({
    fecha: p.fecha.slice(0, 7),
    valor: p.valor,
    inferior: p.limite_inferior ?? p.valor * 0.9,
    superior: p.limite_superior ?? p.valor * 1.1,
  })) ?? []

  return (
    <div>
      <h1 style={{ marginBottom: '0.5rem' }}>Proyección de demanda logística</h1>
      <p style={{ color: 'var(--text-muted)', marginBottom: '1.5rem' }}>
        ARIMA/SARIMA para estacionalidad agrícola. Proyecta demanda por volumen, corredor y sector.
      </p>

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1rem', marginBottom: '1.5rem', alignItems: 'flex-end' }}>
        <label style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Archivo</span>
          <select
            value={filename}
            onChange={e => setFilename(e.target.value)}
            style={{ padding: '0.5rem 0.75rem', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', minWidth: 200 }}
          >
            <option value="">Seleccionar...</option>
            {files.map(f => <option key={f} value={f}>{f}</option>)}
          </select>
        </label>
        <label style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Serie</span>
          <input value={serie} onChange={e => setSerie(e.target.value)} placeholder="volumen" style={{ padding: '0.5rem 0.75rem', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', width: 120 }} />
        </label>
        <label style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Corredor</span>
          <select value={corridor} onChange={e => setCorridor(e.target.value)} style={{ padding: '0.5rem 0.75rem', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', minWidth: 120 }}>
            <option value="">Todos</option>
            {config.corridors.map(c => <option key={c} value={c}>{c}</option>)}
          </select>
        </label>
        <label style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Sector</span>
          <select value={sector} onChange={e => setSector(e.target.value)} style={{ padding: '0.5rem 0.75rem', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', minWidth: 120 }}>
            <option value="">Todos</option>
            {config.sectors.map(s => <option key={s} value={s}>{s}</option>)}
          </select>
        </label>
        <label style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Meses</span>
          <input type="number" min={1} max={24} value={steps} onChange={e => setSteps(Number(e.target.value))} style={{ padding: '0.5rem 0.75rem', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', width: 70 }} />
        </label>
        <button onClick={run} disabled={!filename || loading} style={{ padding: '0.5rem 1.25rem', background: 'var(--accent)', color: 'var(--bg)', border: 'none', borderRadius: 'var(--radius)', fontWeight: 600 }}>Calcular</button>
      </div>

      {error && <p style={{ color: 'var(--danger)', marginBottom: '1rem' }}>{error}</p>}
      {data?.error && <p style={{ color: 'var(--warning)', marginBottom: '1rem' }}>Nota: {data.error}</p>}

      {chartData.length > 0 && (
        <div style={{ background: 'var(--surface)', borderRadius: 'var(--radius)', padding: '1.25rem', marginTop: '1rem', height: 380 }}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData} margin={{ top: 10, right: 20, left: 10, bottom: 10 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis dataKey="fecha" stroke="var(--text-muted)" fontSize={11} />
              <YAxis stroke="var(--text-muted)" fontSize={11} />
              <Tooltip contentStyle={{ background: 'var(--surface-hover)', border: '1px solid var(--border)', borderRadius: 'var(--radius)' }} labelStyle={{ color: 'var(--text)' }} />
              <Legend />
              <Line type="monotone" dataKey="inferior" stroke="var(--text-muted)" strokeDasharray="4 4" strokeWidth={1} dot={false} name="IC inf" />
              <Line type="monotone" dataKey="superior" stroke="var(--text-muted)" strokeDasharray="4 4" strokeWidth={1} dot={false} name="IC sup" />
              <Line type="monotone" dataKey="valor" stroke="var(--accent)" strokeWidth={2} dot={{ fill: 'var(--accent)' }} name="Proyección" />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}
