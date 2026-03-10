import { NavLink } from 'react-router-dom'
import { LayoutDashboard, Upload, TrendingUp, AlertTriangle, Thermometer, Map } from 'lucide-react'

const nav = [
  { to: '/', label: 'Inicio', icon: LayoutDashboard },
  { to: '/upload', label: 'Carga de datos', icon: Upload },
  { to: '/demand', label: 'Demanda logística', icon: TrendingUp },
  { to: '/shrinkage', label: 'Riesgo de merma', icon: AlertTriangle },
  { to: '/thermal', label: 'Alertas térmicas', icon: Thermometer },
  { to: '/corridors', label: 'Escenarios por corredor', icon: Map },
]

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <div style={styles.container}>
      <aside style={styles.aside}>
        <div style={styles.logo}>
          <span style={styles.logoText}>CL Circular</span>
          <span style={styles.logoSub}>Analítica Predictiva</span>
        </div>
        <nav style={styles.nav}>
          {nav.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              style={({ isActive }) => ({ ...styles.navItem, ...(isActive ? styles.navItemActive : {}) })}
            >
              <Icon size={20} />
              {label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <main style={styles.main}>{children}</main>
    </div>
  )
}

const styles: Record<string, React.CSSProperties> = {
  container: {
    display: 'flex',
    minHeight: '100vh',
  },
  aside: {
    width: 260,
    background: 'var(--surface)',
    borderRight: '1px solid var(--border)',
    padding: '1.5rem 0',
  },
  logo: {
    padding: '0 1.25rem 1.5rem',
    borderBottom: '1px solid var(--border)',
    marginBottom: '1rem',
  },
  logoText: {
    display: 'block',
    fontWeight: 700,
    fontSize: '1.25rem',
    color: 'var(--accent)',
  },
  logoSub: {
    fontSize: '0.75rem',
    color: 'var(--text-muted)',
  },
  nav: {
    display: 'flex',
    flexDirection: 'column',
    gap: 2,
  },
  navItem: {
    display: 'flex',
    alignItems: 'center',
    gap: '0.75rem',
    padding: '0.65rem 1.25rem',
    color: 'var(--text-muted)',
    textDecoration: 'none',
    fontSize: '0.9rem',
  },
  navItemActive: {
    color: 'var(--accent)',
    background: 'rgba(74, 222, 128, 0.08)',
    borderRight: '3px solid var(--accent)',
  },
  main: {
    flex: 1,
    padding: '2rem',
    overflow: 'auto',
  },
}
