import { useState, useEffect } from 'react'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import { getShrinkageRisk, listDatasets, getConfig } from '../api/client'
import type { ShrinkageRiskResult } from '../api/client'

export default function ShrinkageRisk() {
  const [files, setFiles] = useState<string[]>([])
  const [config, setConfig] = useState<{ corridors: string[]; sectors: string[] }>({ corridors: [], sectors: [] })
  const [filename, setFilename] = useState('')
  const [sector, setSector] = useState('')
  const [corridor, setCorridor] = useState('')
  const [data, setData] = useState<ShrinkageRiskResult | null>(null)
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
      const res = await getShrinkageRisk(filename, { sector: sector || undefined, corridor: corridor || undefined })
      setData(res)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error')
    } finally {
      setLoading(false)
    }
  }

  const barData = data?.percentiles?.length
    ? [
        { name: 'P5', valor: data.percentiles[0], fill: 'var(--info)' },
        { name: 'P25', valor: data.percentiles[1], fill: 'var(--accent)' },
        { name: 'P50', valor: data.percentiles[2], fill: 'var(--accent-dim)' },
        { name: 'P75', valor: data.percentiles[3], fill: 'var(--warning)' },
        { name: 'P95', valor: data.percentiles[4], fill: 'var(--danger)' },
      ]
    : []

  return (
    <div>
      <h1 style={{ marginBottom: '0.5rem' }}>Riesgo de merma</h1>
      <p style={{ color: 'var(--text-muted)', marginBottom: '1.5rem' }}>
        Estimación probabilística (Monte Carlo) de riesgo de pérdida por sector y corredor.
      </p>

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1rem', marginBottom: '1.5rem', alignItems: 'flex-end' }}>
        <label style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Archivo (con merma_pct)</span>
          <select value={filename} onChange={e => setFilename(e.target.value)} style={{ padding: '0.5rem 0.75rem', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', minWidth: 220 }}>
            <option value="">Seleccionar...</option>
            {files.map(f => <option key={f} value={f}>{f}</option>)}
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
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Corredor</span>
          <select value={corridor} onChange={e => setCorridor(e.target.value)} style={{ padding: '0.5rem 0.75rem', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius)', color: 'var(--text)', minWidth: 120 }}>
            <option value="">Todos</option>
            {config.corridors.map(c => <option key={c} value={c}>{c}</option>)}
          </select>
        </label>
        <button onClick={run} disabled={!filename || loading} style={{ padding: '0.5rem 1.25rem', background: 'var(--accent)', color: 'var(--bg)', border: 'none', borderRadius: 'var(--radius)', fontWeight: 600 }}>Calcular riesgo</button>
      </div>

      {error && <p style={{ color: 'var(--danger)', marginBottom: '1rem' }}>{error}</p>}

      {data && (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))', gap: '1rem', marginBottom: '1.5rem' }}>
            <div style={{ background: 'var(--surface)', padding: '1.25rem', borderRadius: 'var(--radius)', border: '1px solid var(--border)' }}>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>Riesgo esperado</div>
              <div style={{ fontSize: '1.75rem', fontWeight: 700, color: 'var(--accent)' }}>{data.riesgo_esperado_pct.toFixed(2)}%</div>
            </div>
            <div style={{ background: 'var(--surface)', padding: '1.25rem', borderRadius: 'var(--radius)', border: '1px solid var(--border)' }}>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>IC 90%</div>
              <div style={{ fontSize: '1rem', color: 'var(--text)' }}>{data.intervalo_confianza_90[0].toFixed(2)}% — {data.intervalo_confianza_90[1].toFixed(2)}%</div>
            </div>
          </div>
          {barData.length > 0 && (
            <div style={{ background: 'var(--surface)', borderRadius: 'var(--radius)', padding: '1.25rem', height: 280 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={barData} margin={{ top: 10, right: 20, left: 10, bottom: 10 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="name" stroke="var(--text-muted)" fontSize={11} />
                  <YAxis stroke="var(--text-muted)" fontSize={11} label={{ value: '% merma', angle: -90, position: 'insideLeft', style: { fill: 'var(--text-muted)' } }} />
                  <Tooltip contentStyle={{ background: 'var(--surface-hover)', border: '1px solid var(--border)', borderRadius: 'var(--radius)' }} />
                  <Bar dataKey="valor" name="% merma" radius={[4, 4, 0, 0]}>
                    {barData.map((entry, i) => <Cell key={i} fill={entry.fill} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </>
      )}
    </div>
  )
}
