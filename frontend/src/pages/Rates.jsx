import { useEffect, useState } from 'react'
import api, { errorMessage } from '../lib/api'

export default function Rates() {
  const [types,setTypes]=useState([])
  const [form,setForm]=useState({room_type_id:'',start_date:'',end_date:'',nightly_rate:'',min_stay:1,stop_sell:false})
  const [rows,setRows]=useState([])
  const [error,setError]=useState('')
  const [notice,setNotice]=useState('')
  useEffect(()=>{api.get('/room-types').then(r=>{setTypes(r.data);if(r.data.length)setForm(v=>({...v,room_type_id:r.data[0].id}))}).catch(e=>setError(errorMessage(e)))},[])
  async function load(){if(!form.room_type_id||!form.start_date||!form.end_date)return;try{const r=await api.get('/rates',{params:{room_type_id:form.room_type_id,start_date:form.start_date,end_date:form.end_date}});setRows(r.data);setError('')}catch(e){setError(errorMessage(e))}}
  async function save(e){e.preventDefault();setError('');setNotice('');try{const r=await api.put('/rates/range',{...form,nightly_rate:Number(form.nightly_rate),min_stay:Number(form.min_stay)});setNotice(`${r.data.updated_days} daily rates updated.`);await load()}catch(e){setError(errorMessage(e))}}
  return <><div className="page-heading"><div><span className="eyebrow">REVENUE MANAGEMENT</span><h1>Rate calendar</h1><p>Set seasonal nightly rates, minimum stays and stop-sell dates.</p></div></div>
    {error&&<div className="alert">{error}</div>}{notice&&<div className="notice">{notice}</div>}
    <form className="panel settings-form" onSubmit={save}><h2>Apply rate to date range</h2><div className="settings-grid">
      <label>Room category<select required value={form.room_type_id} onChange={e=>setForm(v=>({...v,room_type_id:e.target.value}))}>{types.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></label>
      <label>Nightly rate (INR)<input type="number" min="0.01" step="0.01" required value={form.nightly_rate} onChange={e=>setForm(v=>({...v,nightly_rate:e.target.value}))}/></label>
      <label>Start date<input type="date" required value={form.start_date} onChange={e=>setForm(v=>({...v,start_date:e.target.value}))}/></label>
      <label>End date<input type="date" required min={form.start_date} value={form.end_date} onChange={e=>setForm(v=>({...v,end_date:e.target.value}))}/></label>
      <label>Minimum stay (nights)<input type="number" min="1" max="90" value={form.min_stay} onChange={e=>setForm(v=>({...v,min_stay:e.target.value}))}/></label>
      <label className="check-label"><input type="checkbox" checked={form.stop_sell} onChange={e=>setForm(v=>({...v,stop_sell:e.target.checked}))}/> Stop selling this category for these dates</label>
    </div><div className="form-row"><button className="btn-primary">Apply to dates</button><button type="button" className="btn-secondary" onClick={load}>Load calendar entries</button></div></form>
    <section className="panel"><h2>Saved daily rates</h2><div className="table-wrap"><table><thead><tr><th>Date</th><th>Nightly rate</th><th>Minimum stay</th><th>Sale status</th></tr></thead><tbody>{rows.map(r=><tr key={r.id}><td>{r.rate_date}</td><td>₹{Number(r.nightly_rate).toFixed(2)}</td><td>{r.min_stay} nights</td><td>{r.stop_sell?'Closed':'Open'}</td></tr>)}</tbody></table></div>{!rows.length&&<div className="empty">Choose a room category and date range, then load saved rates.</div>}</section>
  </>
}
