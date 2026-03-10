import { Link } from 'react-router-dom'
import { Upload, TrendingUp, AlertTriangle, Thermometer, Map } from 'lucide-react'

const cards = [
  { to: '/upload', title: 'Carga de datos', desc: 'Sube CSV o Excel: volúmenes, temperaturas, mermas, rutas, clientes por sector (frutas, verduras, flores).', icon: Upload },
  { to: '/demand', title: 'Proyección de demanda', desc: 'Pronósticos ARIMA/SARIMA para demanda logística y picos estacionales.', icon: TrendingUp },
  { to: '/shrinkage', title: 'Riesgo de merma', desc: 'Estimación probabilística (Monte Carlo) de riesgo de pérdida por sector/corredor.', icon: AlertTriangle },
  { to: '/thermal', title: 'Alertas térmicas', desc: 'Desviaciones de temperatura respecto a objetivo y alertas por severidad.', icon: Thermometer },
  { to: '/corridors', title: 'Escenarios por corredor', desc: 'Crecimiento proyectado México–Texas–Florida y dimensión de expansión.', icon: Map },
]

export default function Home() {
  return (
    <div>
      <h1 style={{ fontSize: '1.75rem', marginBottom: '0.5rem' }}>Plataforma de Analítica Predictiva</h1>
      <p style={{ color: 'var(--text-muted)', marginBottom: '2rem' }}>
        Carga tus bases de datos, ejecuta el motor de proyección (series de tiempo, regresión multivariada, Monte Carlo)
        y obtén proyecciones de demanda, riesgo de merma, alertas térmicas y escenarios por corredor.
      </p>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '1.25rem' }}>
        {cards.map(({ to, title, desc, icon: Icon }) => (
          <Link
            key={to}
            to={to}
            style={{
              background: 'var(--surface)',
              border: '1px solid var(--border)',
              borderRadius: 'var(--radius)',
              padding: '1.5rem',
              textDecoration: 'none',
              color: 'inherit',
              display: 'block',
              transition: 'border-color .2s, background .2s',
            }}
            onMouseOver={e => {
              e.currentTarget.style.borderColor = 'var(--accent)'
              e.currentTarget.style.background = 'var(--surface-hover)'
            }}
            onMouseOut={e => {
              e.currentTarget.style.borderColor = 'var(--border)'
              e.currentTarget.style.background = 'var(--surface)'
            }}
          >
            <Icon size={28} color="var(--accent)" style={{ marginBottom: '0.75rem' }} />
            <h2 style={{ fontSize: '1.1rem', marginBottom: '0.5rem' }}>{title}</h2>
            <p style={{ fontSize: '0.875rem', color: 'var(--text-muted)', margin: 0 }}>{desc}</p>
          </Link>
        ))}
      </div>
    </div>
  )
}
