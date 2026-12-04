import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Hotel } from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { errorMessage } from '../lib/api'

export default function Register() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({name:'', email:'', password:'', hotel_name:'', hotel_slug:''})
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  function change(key, value) {
    setForm(old => ({...old, [key]: value}))
  }
  function slugify(value) {
    return value.toLowerCase().trim().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
  }
  async function submit(e) {
    e.preventDefault(); setError(''); setBusy(true)
    try {
      await register(form)
      navigate('/app')
    } catch (err) { setError(errorMessage(err)) }
    finally { setBusy(false) }
  }
  return <div className="auth-page"><form className="auth-card wide" onSubmit={submit}>
    <div className="brand"><Hotel/> BookFlow <span>AI</span></div>
    <h1>Set up your hotel</h1><p>This one-time setup creates the hotel owner account for this installation.</p>
    {error && <div className="alert">{error}</div>}
    <label>Your name<input required minLength="2" value={form.name} onChange={e=>change('name',e.target.value)}/></label>
    <label>Email<input type="email" required value={form.email} onChange={e=>change('email',e.target.value)}/></label>
    <label>Password (minimum 12 characters)<input type="password" required minLength="12" value={form.password} onChange={e=>change('password',e.target.value)}/></label>
    <label>Hotel name<input required value={form.hotel_name} onChange={e=>{change('hotel_name',e.target.value);change('hotel_slug',slugify(e.target.value))}}/></label>
    <label>Hotel URL slug<input required minLength="3" pattern="[a-z0-9]+(-[a-z0-9]+)*" value={form.hotel_slug} onChange={e=>change('hotel_slug',slugify(e.target.value))}/><small>Public booking URL uses this slug.</small></label>
    <button className="btn-primary" disabled={busy}>{busy ? 'Creating…' : 'Initialize hotel'}</button>
    <small>Already registered? <Link to="/login">Sign in</Link></small>
  </form></div>
}
