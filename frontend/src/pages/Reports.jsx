import { useEffect, useState } from 'react'
import { BedDouble, CalendarCheck, Wallet, Users, TrendingUp } from 'lucide-react'
import api, { errorMessage } from '../lib/api'

const money = value => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(Number(value || 0))

export default function Reports() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { api.get('/reports/summary').then(r => setData(r.data)).catch(e => setError(errorMessage(e))) }, [])
  const cards = data ? [
    { label: 'Collected revenue', value: money(data.revenue_collected), icon: Wallet },
    { label: 'Pending payments', value: money(data.pending_payments), icon: TrendingUp },
    { label: 'Occupancy today', value: `${data.occupancy_rate}%`, icon: BedDouble },
    { label: 'Active reservations', value: data.active_bookings, icon: CalendarCheck },
    { label: 'Total reservations', value: data.total_bookings, icon: CalendarCheck },
    { label: 'Guest profiles', value: data.total_guests, icon: Users },
  ] : []
  return <>
    <div className="page-heading"><div><span className="eyebrow">BUSINESS PERFORMANCE</span><h1>Reports & analytics</h1><p>Live operational summary from your booking and payment records.</p></div></div>
    {error && <div className="alert">{error}</div>}
    {!data && !error ? <div className="panel empty">Loading hotel performance…</div> : <div className="report-grid">{cards.map(({label,value,icon:Icon}) => <article className="stat-card" key={label}><div className="stat-icon"><Icon/></div><small>{label}</small><strong>{value}</strong></article>)}</div>}
    {data && <section className="panel report-note"><h2>Room occupancy</h2><p>{data.occupied_rooms} of {data.total_rooms} sellable rooms are occupied today. This figure is calculated from confirmed and checked-in reservations for the current server date.</p></section>}
  </>
}
