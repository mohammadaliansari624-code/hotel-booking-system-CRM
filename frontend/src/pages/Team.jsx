import { useEffect, useState } from 'react'
import api, { errorMessage } from '../lib/api'

export default function Team() {
  const [rows,setRows]=useState([])
  const [email,setEmail]=useState('')
  const [role,setRole]=useState('staff')
  const [phone,setPhone]=useState('')
  const [invite,setInvite]=useState(null)
  const [error,setError]=useState('')
  const [notice,setNotice]=useState('')
  async function load(){try{const r=await api.get('/team');setRows(r.data);setError('')}catch(e){setError(errorMessage(e))}}
  useEffect(()=>{load()},[])
  async function createInvite(e){e.preventDefault();setError('');setInvite(null);try{const r=await api.post('/team/invitations',{email,role,phone:phone||null});setInvite(r.data);setEmail('');setPhone('');await load()}catch(e){setError(errorMessage(e))}}
  async function changeRole(row,next){try{await api.patch(`/team/${row.membership_id}`,{role:next});setNotice('Role updated.');await load()}catch(e){setError(errorMessage(e))}}
  async function updatePhone(row,next){try{await api.patch(`/team/${row.membership_id}/contact`,{phone:next||null});setNotice('Staff contact updated.');await load()}catch(e){setError(errorMessage(e))}}
  async function remove(row){if(!window.confirm(`Remove ${row.email} from this hotel?`))return;try{await api.delete(`/team/${row.membership_id}`);setNotice('Team member removed.');await load()}catch(e){setError(errorMessage(e))}}
  return <><div className="page-heading"><div><span className="eyebrow">ACCESS CONTROL</span><h1>Hotel staff</h1><p>Manage reception, manager and housekeeping staff access for this hotel.</p></div></div>
    {error&&<div className="alert">{error}</div>}{notice&&<div className="notice">{notice}</div>}
    <form className="panel invite-form" onSubmit={createInvite}><h2>Add hotel staff</h2><div className="form-row"><label>Email<input type="email" required value={email} onChange={e=>setEmail(e.target.value)}/></label><label>Staff WhatsApp number<input type="tel" value={phone} onChange={e=>setPhone(e.target.value)} placeholder="919876543210"/></label><label>Role<select value={role} onChange={e=>setRole(e.target.value)}><option value="staff">Staff</option><option value="manager">Manager</option><option value="admin">Admin</option></select></label></div><button className="btn-primary">Create invitation</button>
      {invite&&<div className="notice"><b>Invitation token created</b><p>Send this token securely to the invited user. It expires at {new Date(invite.expires_at).toLocaleString()}.</p><code className="invite-token">{window.location.origin}/accept-invitation?token={invite.token}</code><button type="button" className="btn-secondary" onClick={()=>navigator.clipboard.writeText(`${window.location.origin}/accept-invitation?token=${invite.token}`)}>Copy invitation link</button></div>}
    </form>
    <section className="panel"><h2>Hotel staff accounts</h2><div className="table-wrap"><table><thead><tr><th>Name</th><th>Email</th><th>WhatsApp phone</th><th>Role</th><th>Status</th><th>Action</th></tr></thead><tbody>{rows.map(row=><tr key={row.membership_id}><td>{row.name}</td><td>{row.email}</td><td><input aria-label="Staff WhatsApp phone" defaultValue={row.phone||''} placeholder="91..." onBlur={e=>{if(e.target.value!== (row.phone||''))updatePhone(row,e.target.value)}}/></td><td>{row.role==='owner'?'Owner':<select value={row.role} onChange={e=>changeRole(row,e.target.value)}><option value="admin">Admin</option><option value="manager">Manager</option><option value="staff">Staff</option></select>}</td><td>{row.is_active?'Active':'Inactive'}</td><td>{row.role!=='owner'&&<button className="text-action danger-text" onClick={()=>remove(row)}>Remove</button>}</td></tr>)}</tbody></table></div></section>
  </>
}
