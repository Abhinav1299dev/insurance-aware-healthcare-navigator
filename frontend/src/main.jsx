import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import 'leaflet/dist/leaflet.css'
import './styles.css'
import { AppProvider, useApp } from './context'
import { LangProvider } from './i18n'
import Layout from './components/Layout'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Policies from './pages/Policies'
import PolicyDetail from './pages/PolicyDetail'
import FindCare from './pages/FindCare'
import Results from './pages/Results'
import History from './pages/History'
import Hospitals from './pages/Hospitals'
import Admin from './pages/Admin'
import Welcome from './pages/Welcome'
import HospitalProfile from './pages/HospitalProfile'
import AdmissionPlan from './pages/AdmissionPlan'
import Claims from './pages/Claims'
import ClaimDetail from './pages/ClaimDetail'
import VerifyCard from './pages/VerifyCard'

function Protected({ children, roles }) {
  const { user, ready } = useApp()
  if (!ready) return <div className="empty"><div className="spinner dark" style={{ margin: '80px auto' }} /></div>
  if (!user) return <Navigate to="/welcome" replace />
  if (roles && !roles.includes(user.role)) return <Navigate to="/" replace />
  return <Layout>{children}</Layout>
}

function App() {
  return (
    <Routes>
      <Route path="/welcome" element={<Welcome />} />
      <Route path="/verify/:token" element={<VerifyCard />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Login register />} />
      <Route path="/" element={<Protected><Dashboard /></Protected>} />
      <Route path="/policies" element={<Protected><Policies /></Protected>} />
      <Route path="/policies/:id" element={<Protected><PolicyDetail /></Protected>} />
      <Route path="/find" element={<Protected><FindCare /></Protected>} />
      <Route path="/results/:id" element={<Protected><Results /></Protected>} />
      <Route path="/results/:id/plan/:hid" element={<Protected><AdmissionPlan /></Protected>} />
      <Route path="/claims" element={<Protected><Claims /></Protected>} />
      <Route path="/claims/:id" element={<Protected><ClaimDetail /></Protected>} />
      <Route path="/history" element={<Protected><History /></Protected>} />
      <Route path="/hospitals" element={<Protected><Hospitals /></Protected>} />
      <Route path="/hospitals/:id" element={<Protected><HospitalProfile /></Protected>} />
      <Route path="/admin" element={<Protected roles={['staff', 'admin']}><Admin /></Protected>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <LangProvider><AppProvider><App /></AppProvider></LangProvider>
    </BrowserRouter>
  </React.StrictMode>
)
