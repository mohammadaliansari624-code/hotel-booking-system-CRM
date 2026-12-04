import { useEffect, useState } from 'react'
import { BedDouble, CalendarCheck, Layers3, ArrowUpRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import api, { errorMessage } from '../lib/api'

export default function Overview() {
  const [rooms, setRooms] = useState([])
  const [types, setTypes] = useState([])
  const [reservations, setReservations] = useState([])
  const [report, setReport] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    Promise.all([api.get('/rooms'), api.get('/room-types'), api.get('/reservations')])
      .then(([r,t,b]) => {setRooms(r.data);setTypes(t.data);setReservations(b.data)})
      .catch(e => setError(errorMessage(e)))
  }, [])
  const cards = [
    {label:'Physical rooms', value:rooms.length, icon:BedDouble},
    {label:'Room categories', value:types.length, icon:Layers3},
    {label:'Reservations', value:reservations.length, icon:CalendarCheck},
    {label:'Occupancy today', value:report ? `${report.occupancy_rate}%` : '—', icon:CalendarCheck},
    {label:'Collected revenue', value:report ? `₹${Number(report.revenue_collected).toLocaleString('en-IN')}` : '—', icon:Layers3},
  ]
  return <>
    <div className="page-heading"><div><span className="eyebrow">OVERVIEW</span><h1>Good to see you</h1><p>Here’s what’s happening at your property.</p></div><Link className="btn-primary compact" to="/app/inventory">Manage inventory <ArrowUpRight size={16}/></Link></div>
    {error && <div className="alert">{error}</div>}
    <div className="stat-grid">{cards.map(({label,value,icon:Icon})=><article className="stat-card" key={label}><div className="stat-icon"><Icon/></div><small>{label}</small><strong>{value}</strong></article>)}</div>
    <section className="panel"><div className="panel-heading"><div><h2>Recent reservations</h2><p>Latest bookings for your hotel</p></div><Link to="/app/reservations">View all</Link></div>
      {reservations.length ? <div className="table-wrap"><table><thead><tr><th>Reference</th><th>Guest</th><th>Stay</th><th>Room</th><th>Status</th></tr></thead><tbody>{reservations.slice(0,6).map(b=><tr key={b.id}><td>{b.booking_reference}</td><td>{b.guest_name}</td><td>{b.check_in} → {b.check_out}</td><td>{b.room_number || '—'}</td><td><span className="status">{b.status}</span></td></tr>)}</tbody></table></div> : <div className="empty">No reservations yet. Your bookings will appear here.</div>}
    </section>
  </>
}
