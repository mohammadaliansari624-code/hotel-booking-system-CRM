import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Hotel } from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { errorMessage } from '../lib/api'

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault(); setError(''); setBusy(true)
    try {
      const hotels = await login(email, password)
      if (!hotels.length) throw new Error('Your account is not linked to an active hotel.')
      navigate('/app')
    } catch (err) { setError(errorMessage(err)) }
    finally { setBusy(false) }
  }
  return <div className="auth-page"><form className="auth-card" onSubmit={submit}>
    <div className="brand"><Hotel/> BookFlow <span>AI</span></div>
    <h1>Welcome back</h1><p>Sign in to manage your hotel.</p>
    {error && <div className="alert">{error}</div>}
    <label>Email address<input type="email" required value={email} onChange={e => setEmail(e.target.value)} autoComplete="email"/></label>
    <label>Password<input type="password" required value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password"/></label>
    <button className="btn-primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
    <small>First-time hotel setup? <Link to="/register">Initialize this hotel</Link></small>
  </form></div>
}
