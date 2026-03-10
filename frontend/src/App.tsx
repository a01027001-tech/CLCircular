import { BrowserRouter, Routes, Route, NavLink } from 'react-router-dom'
import Layout from './components/Layout'
import DataUpload from './pages/DataUpload'
import DemandForecast from './pages/DemandForecast'
import ShrinkageRisk from './pages/ShrinkageRisk'
import ThermalAlerts from './pages/ThermalAlerts'
import CorridorScenarios from './pages/CorridorScenarios'
import Home from './pages/Home'

function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/upload" element={<DataUpload />} />
          <Route path="/demand" element={<DemandForecast />} />
          <Route path="/shrinkage" element={<ShrinkageRisk />} />
          <Route path="/thermal" element={<ThermalAlerts />} />
          <Route path="/corridors" element={<CorridorScenarios />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  )
}

export default App
