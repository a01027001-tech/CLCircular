import { useState, useCallback, useRef } from 'react'
import { Upload, CheckCircle } from 'lucide-react'
import { uploadFile, listDatasets } from '../api/client'

export default function DataUpload() {
  const [result, setResult] = useState<{ filename: string; rows: number; message: string } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [files, setFiles] = useState<string[]>([])
  const [loading, setLoading] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  const loadList = useCallback(async () => {
    try {
      const { files: list } = await listDatasets()
      setFiles(list)
    } catch {
      setFiles([])
    }
  }, [])

  const onFileChange = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setError(null)
    setResult(null)
    setLoading(true)
    try {
      const res = await uploadFile(file)
      setResult({ filename: res.filename, rows: res.rows, message: res.message })
      loadList()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error al subir')
    } finally {
      setLoading(false)
    }
    e.target.value = ''
  }, [loadList])

  return (
    <div>
      <h1 style={{ marginBottom: '0.5rem' }}>Carga de datos</h1>
      <p style={{ color: 'var(--text-muted)', marginBottom: '1.5rem' }}>
        Sube archivos CSV o Excel con volúmenes transportados, tiempos de tránsito, temperaturas, mermas, incidencias, rutas o clientes por sector.
      </p>

      <div
        onClick={() => !loading && inputRef.current?.click()}
        role="button"
        tabIndex={0}
        onKeyDown={e => e.key === 'Enter' && !loading && inputRef.current?.click()}
        style={{
          border: '2px dashed var(--border)',
          borderRadius: 'var(--radius)',
          padding: '2.5rem',
          textAlign: 'center',
          cursor: loading ? 'not-allowed' : 'pointer',
          background: 'var(--surface)',
          transition: 'border-color .2s, background .2s',
        }}
        onMouseOver={e => !loading && (e.currentTarget.style.borderColor = 'var(--accent)')}
        onMouseOut={e => (e.currentTarget.style.borderColor = 'var(--border)')}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".csv,.xlsx,.xls"
          onChange={onFileChange}
          style={{ display: 'none' }}
        />
        <Upload size={40} color="var(--accent)" style={{ marginBottom: '0.75rem' }} />
        <p style={{ margin: 0 }}>Haz clic o arrastra un CSV o Excel aquí</p>
        <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginTop: '0.5rem' }}>Máx. 50 MB</p>
      </div>

      {loading && <p style={{ marginTop: '1rem', color: 'var(--text-muted)' }}>Subiendo y validando...</p>}
      {error && <p style={{ marginTop: '1rem', color: 'var(--danger)' }}>{error}</p>}
      {result && (
        <div style={{ marginTop: '1rem', padding: '1rem', background: 'var(--surface)', borderRadius: 'var(--radius)', display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <CheckCircle size={24} color="var(--accent)" />
          <div>
            <strong>{result.filename}</strong> — {result.rows} registros cargados.
            <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>{result.message}</div>
          </div>
        </div>
      )}

      <h2 style={{ marginTop: '2rem', marginBottom: '0.75rem', fontSize: '1.1rem' }}>Archivos disponibles</h2>
      <button
        type="button"
        onClick={loadList}
        style={{
          marginBottom: '0.75rem',
          padding: '0.5rem 1rem',
          background: 'var(--surface-hover)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius)',
          color: 'var(--text)',
        }}
      >
        Actualizar lista
      </button>
      <ul style={{ margin: 0, paddingLeft: '1.25rem', color: 'var(--text-muted)' }}>
        {files.length === 0 && !result ? 'Aún no hay archivos. Sube uno arriba.' : files.map(f => <li key={f}>{f}</li>)}
      </ul>
    </div>
  )
}
