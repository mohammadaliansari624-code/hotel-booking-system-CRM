import { Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './auth/AuthContext'
import ProtectedRoute from './components/ProtectedRoute'
import DashboardLayout from './components/DashboardLayout'
import Login from './pages/Login'
import Register from './pages/Register'
import Overview from './pages/Overview'
import Inventory from './pages/Inventory'
import Reservations from './pages/Reservations'
import PublicHotel from './pages/PublicHotel'
import Settings from './pages/Settings'
import Team from './pages/Team'
import Inbox from './pages/Inbox'
import Payments from './pages/Payments'
import AcceptInvitation from './pages/AcceptInvitation'
import Rates from './pages/Rates'
import Guests from './pages/Guests'
import Reports from './pages/Reports'
import Housekeeping from './pages/Housekeeping'
import Hospitality from './pages/Hospitality'
import MediaLibrary from './pages/MediaLibrary'

export default function App() {
  return <AuthProvider><Routes>
    <Route path="/" element={<PublicHotel/>}/>
    <Route path="/login" element={<Login/>}/>
    <Route path="/register" element={<Register/>}/>
    <Route path="/accept-invitation" element={<AcceptInvitation/>}/>
    <Route path="/hotel/:slug" element={<PublicHotel/>}/>
    <Route element={<ProtectedRoute/>}>
      <Route path="/app" element={<DashboardLayout/>}>
        <Route index element={<Overview/>}/>
        <Route path="inventory" element={<Inventory/>}/>
        <Route path="media" element={<MediaLibrary/>}/>
        <Route path="rates" element={<Rates/>}/>
        <Route path="reservations" element={<Reservations/>}/>
        <Route path="payments" element={<Payments/>}/>
        <Route path="guests" element={<Guests/>}/>
        <Route path="housekeeping" element={<Housekeeping/>}/>
        <Route path="hospitality" element={<Hospitality/>}/>
        <Route path="reports" element={<Reports/>}/>
        <Route path="whatsapp" element={<Inbox/>}/>
        <Route path="team" element={<Team/>}/>
        <Route path="settings" element={<Settings/>}/>
      </Route>
    </Route>
    <Route path="*" element={<Navigate to="/" replace/>}/>
  </Routes></AuthProvider>
}
