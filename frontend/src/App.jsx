import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { useAuth } from './auth.jsx'
import { Landing, Login, Register, AdminSetup } from './pages/Auth.jsx'
import PatientApp from './pages/Patient.jsx'
import DoctorApp from './pages/Doctor.jsx'
import StaffApp from './pages/Staff.jsx'
import AdminApp from './pages/Admin.jsx'
import Companion from './Companion.jsx'

// A portal only opens for a session whose role matches it. Anything else is sent to that portal's own login page.
function Guard({ role, children }) {
  const { user, ready } = useAuth()
  if (!ready) return <div className="loadingline">Loading…</div>
  if (!user || user.role !== role) return <Navigate to={`/${role}/login`} replace />
  return children
}

export default function App() {
  const { pathname } = useLocation()
  // Inside a portal the sidebar's "AI Assistant" entry opens the companion; the floating button is only for public pages.
  const publicPage = pathname === '/' || /\/(login|register|setup)$/.test(pathname)
  return (
    <>
      <Routes>
        <Route path="/" element={<Landing />} />
        {['patient', 'doctor', 'staff', 'admin'].map((r) => <Route key={r} path={`/${r}/login`} element={<Login role={r} />} />)}
        {['patient', 'doctor', 'staff'].map((r) => <Route key={r} path={`/${r}/register`} element={<Register role={r} />} />)}
        <Route path="/admin/setup" element={<AdminSetup />} />
        <Route path="/patient/*" element={<Guard role="patient"><PatientApp /></Guard>} />
        <Route path="/doctor/*" element={<Guard role="doctor"><DoctorApp /></Guard>} />
        <Route path="/staff/*" element={<Guard role="staff"><StaffApp /></Guard>} />
        <Route path="/admin/*" element={<Guard role="admin"><AdminApp /></Guard>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <Companion launcher={publicPage} />
    </>
  )
}
