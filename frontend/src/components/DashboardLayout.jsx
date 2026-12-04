import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard, BedDouble, CalendarDays, LogOut, Hotel, CreditCard, Image, ExternalLink,
  MessageCircle, Users, Settings, Tags, Contact, BarChart3, ClipboardCheck, Utensils,
} from 'lucide-react'
import { useAuth } from '../auth/AuthContext'

export default function DashboardLayout() {
  const { user, hotels, logout } = useAuth()
  const navigate = useNavigate()
  function signOut() {
    logout()
    navigate('/login')
  }
  return (
    <div className="dashboard-shell">
      <aside className="sidebar">
        <div className="brand"><Hotel size={22}/> BookFlow <span>AI</span></div>
        <div className="side-label">HOTEL MANAGEMENT</div>
        <nav>
          <NavLink to="/app" end><LayoutDashboard size={18}/> Overview</NavLink>
          <NavLink to="/app/reservations"><CalendarDays size={18}/> Reservations</NavLink>
          <NavLink to="/app/inventory"><BedDouble size={18}/> Rooms & inventory</NavLink>
          <NavLink to="/app/media"><Image size={18}/> Media Library</NavLink>
          <NavLink to="/app/rates"><Tags size={18}/> Rate calendar</NavLink>
          <NavLink to="/app/guests"><Contact size={18}/> Guests</NavLink>
          <NavLink to="/app/payments"><CreditCard size={18}/> Payments</NavLink>
          <NavLink to="/app/housekeeping"><ClipboardCheck size={18}/> Housekeeping</NavLink>
          <NavLink to="/app/hospitality"><Utensils size={18}/> Dining & offers</NavLink>
          <NavLink to="/app/reports"><BarChart3 size={18}/> Reports</NavLink>
          <NavLink to="/app/whatsapp"><MessageCircle size={18}/> WhatsApp & automation</NavLink>
          <NavLink to="/app/team"><Users size={18}/> Staff & access</NavLink>
          <NavLink to="/app/settings"><Settings size={18}/> Hotel settings</NavLink>
        </nav>
        <div className="sidebar-bottom">
          <div className="user-mini"><div className="avatar">{user?.name?.[0]?.toUpperCase() || 'U'}</div><div><b>{user?.name}</b><small>{user?.email}</small></div></div>
          <button className="nav-logout" onClick={signOut}><LogOut size={17}/> Sign out</button>
        </div>
      </aside>
      <main className="dashboard-main">
        <header className="topbar">
          <div><small>HOTEL MANAGEMENT SYSTEM</small><strong>{hotels?.[0]?.name || 'Manage your property'}</strong></div>
          <div style={{display:"flex",alignItems:"center",gap:14}}><span className="topbar-hotel-label">Single-hotel installation</span><a className="btn-secondary compact" href="/" target="_blank" rel="noreferrer"><ExternalLink size={15}/> Go to Website</a></div>
        </header>
        <div className="page-content"><Outlet /></div>
      </main>
    </div>
  )
}
