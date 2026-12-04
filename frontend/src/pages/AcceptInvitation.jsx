import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import api, { errorMessage } from '../lib/api'

export default function AcceptInvitation() {
  const [params]=useSearchParams()
  const [form,setForm]=useState({token:params.get('token')||'',name:'',password:''})
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  async function submit(e){e.preventDefault();setBusy(true);setError('');try{const r=await api.post('/team/invitations/accept',form);localStorage.setItem('bf_access_token',r.data.access_token);window.location.assign('/app')}catch(e){setError(errorMessage(e))}finally{setBusy(false)}}
  return <main className="auth-page"><form className="auth-card" onSubmit={submit}><div className="brand">BookFlow <span>AI</span></div><h1>Join hotel team</h1><p>Accept your invitation to access the hotel dashboard.</p>{error&&<div className="alert">{error}</div>}<label>Invitation token<input required value={form.token} onChange={e=>setForm(v=>({...v,token:e.target.value}))}/></label><label>Your name<input required minLength="2" value={form.name} onChange={e=>setForm(v=>({...v,name:e.target.value}))}/></label><label>Password (new account: create one; existing account: current password)<input required type="password" minLength="12" value={form.password} onChange={e=>setForm(v=>({...v,password:e.target.value}))}/></label><button className="btn-primary" disabled={busy}>{busy?'Accepting…':'Accept invitation'}</button></form></main>
}
