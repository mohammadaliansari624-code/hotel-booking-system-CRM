import { useEffect, useState } from 'react'
import { Contact, Search, MessageCircle } from 'lucide-react'
import api, { errorMessage } from '../lib/api'

export default function Guests() {
  const [guests, setGuests] = useState([])
  const [search, setSearch] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  async function load(term = search) {
    setLoading(true)
    try {
      const response = await api.get('/guests', { params: term ? { search: term } : {} })
      setGuests(response.data)
      setError('')
    } catch (err) { setError(errorMessage(err)) }
    finally { setLoading(false) }
  }
  useEffect(() => { load('') }, [])

  return <>
    <div className="page-heading"><div><span className="eyebrow">GUEST RELATIONSHIPS</span><h1>Guest directory</h1><p>Guest profiles and booking history captured by this hotel.</p></div></div>
    {error && <div className="alert">{error}</div>}
    <section className="panel">
      <form className="guest-search" onSubmit={e => { e.preventDefault(); load() }}>
        <label><Search size={16}/> Search guests<input value={search} onChange={e => setSearch(e.target.value)} placeholder="Name, phone or email"/></label>
        <button className="btn-primary compact">Search</button>
      </form>
      {loading ? <div className="empty">Loading guest records…</div> : guests.length ? <div className="table-wrap"><table><thead><tr><th>Guest</th><th>Contact</th><th>Bookings</th><th>WhatsApp consent</th><th>Joined</th></tr></thead><tbody>
        {guests.map(guest => <tr key={guest.id}><td><b>{guest.name}</b></td><td>{guest.phone}<small className="cell-sub">{guest.email || 'No email provided'}</small></td><td>{guest.booking_count}</td><td>{guest.whatsapp_opt_in ? <span className="status available"><MessageCircle size={12}/> Opted in</span> : <span className="status">Not opted in</span>}</td><td>{guest.created_at ? new Date(guest.created_at).toLocaleDateString() : '—'}</td></tr>)}
      </tbody></table></div> : <div className="empty"><Contact size={24}/><p>No guest records found yet. Guests are added automatically when a booking is created.</p></div>}
    </section>
  </>
}
