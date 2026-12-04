import { useEffect, useState } from 'react'
import api, { errorMessage } from '../lib/api'

export default function Reservations() {
  const [rows,setRows]=useState([])
  const [error,setError]=useState('')
  const [notice,setNotice]=useState('')
  const [filter,setFilter]=useState('')
  async function load(){try{const q=filter?`?status=${encodeURIComponent(filter)}`:'';const r=await api.get(`/reservations${q}`);setRows(r.data);setError('')}catch(e){setError(errorMessage(e))}}
  useEffect(()=>{load()},[filter])
  async function transition(id, action){
    try{await api.post(`/reservations/${id}/${action}`);await load()}catch(e){setError(errorMessage(e))}
  }
  async function cancel(id,ref){
    if(!window.confirm(`Cancel reservation ${ref}?`))return
    try{const r=await api.post(`/reservations/${id}/cancel`);await load();if(r.data.refund_required)setNotice('Reservation cancelled. A refund is still required; process it from the Payments page.')}catch(e){setError(errorMessage(e))}
  }
  return <>
    <div className="page-heading"><div><span className="eyebrow">BOOKING OPERATIONS</span><h1>Reservations</h1><p>Review guest bookings and reservation status.</p></div><select className="filter-select" value={filter} onChange={e=>setFilter(e.target.value)}><option value="">All statuses</option>{['confirmed','pending_payment','cancelled','checked_in','checked_out','no_show'].map(s=><option key={s}>{s}</option>)}</select></div>
    {error&&<div className="alert">{error}</div>}{notice&&<div className="notice">{notice}</div>}
    <section className="panel"><div className="table-wrap"><table><thead><tr><th>Booking ref</th><th>Guest</th><th>Dates</th><th>Room</th><th>Total</th><th>Status</th><th>Payment</th><th>Actions</th></tr></thead><tbody>{rows.map(b=><tr key={b.id}><td><b>{b.booking_reference}</b></td><td>{b.guest_name}<small className="cell-sub">{b.guest_phone}</small></td><td>{b.check_in}<small className="cell-sub">to {b.check_out}</small></td><td>{b.room_number||'—'}</td><td>₹{Number(b.total_amount).toFixed(2)}</td><td><span className="status">{b.status}</span></td><td><span className="status">{b.payment_status||'—'}</span></td><td className="action-cell">
      {b.status==='confirmed'&&<><button className="text-action" onClick={()=>transition(b.id,'check-in')}>Check in</button><button className="text-action" onClick={()=>transition(b.id,'no-show')}>No-show</button></>}
      {b.status==='checked_in'&&<button className="text-action" onClick={()=>transition(b.id,'check-out')}>Check out</button>}
      {!['cancelled','checked_out','no_show'].includes(b.status)&&<button className="text-action danger-text" onClick={()=>cancel(b.id,b.booking_reference)}>Cancel</button>}
    </td></tr>)}</tbody></table></div>{!rows.length&&<div className="empty">No reservations match this filter.</div>}</section>
  </>
}
