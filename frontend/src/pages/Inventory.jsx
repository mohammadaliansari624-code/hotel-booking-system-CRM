import { useEffect, useState } from 'react'
import { Plus, RefreshCw, X } from 'lucide-react'
import api, { errorMessage } from '../lib/api'

export default function Inventory() {
  const [types,setTypes] = useState([])
  const [rooms,setRooms] = useState([])
  const [tab,setTab] = useState('rooms')
  const [error,setError] = useState('')
  const [notice,setNotice] = useState('')
  const [modal,setModal] = useState('')
  const [typeForm,setTypeForm] = useState({name:'',description:'',image_url:'',bed_type:'',room_size_sqft:'',amenities:'',max_adults:2,max_children:0,base_price:''})
  const [roomForm,setRoomForm] = useState({room_type_id:'',room_number:'',floor:''})
  const [busy,setBusy] = useState(false)
  const [typeImageFile,setTypeImageFile] = useState(null)
  const [typeImagePreview,setTypeImagePreview] = useState('')

  async function load() {
    setError('')
    try {
      const [t,r] = await Promise.all([api.get('/room-types?include_inactive=true'),api.get('/rooms')])
      setTypes(t.data); setRooms(r.data)
      if (!roomForm.room_type_id && t.data.length) setRoomForm(f=>({...f,room_type_id:t.data.find(x=>x.is_active)?.id || ''}))
    } catch(e) { setError(errorMessage(e)) }
  }
  useEffect(()=>{load()},[])
  async function createType(e) {
    e.preventDefault();setBusy(true);setError('');setNotice('')
    try { let imageUrl = typeForm.image_url || ''; if (typeImageFile) { const fd = new FormData(); fd.append('file', typeImageFile); fd.append('category','room'); const uploaded = await api.post('/media/upload', fd, {headers:{'Content-Type':'multipart/form-data'}}); imageUrl = uploaded.data.url } await api.post('/room-types',{...typeForm,image_url:imageUrl,amenities:typeForm.amenities.split('\n').map(x=>x.trim()).filter(Boolean),room_size_sqft:typeForm.room_size_sqft?Number(typeForm.room_size_sqft):null,max_adults:Number(typeForm.max_adults),max_children:Number(typeForm.max_children),base_price:typeForm.base_price});setModal('');setTypeForm({name:'',description:'',image_url:'',bed_type:'',room_size_sqft:'',amenities:'',max_adults:2,max_children:0,base_price:''});setTypeImageFile(null);setTypeImagePreview('');setNotice('Room category created.');await load() }
    catch(e){setError(errorMessage(e))} finally{setBusy(false)}
  }
  async function createRoom(e) {
    e.preventDefault();setBusy(true);setError('');setNotice('')
    try { await api.post('/rooms',roomForm);setModal('');setRoomForm(f=>({...f,room_number:'',floor:''}));setNotice('Physical room added.');await load() }
    catch(e){setError(errorMessage(e))} finally{setBusy(false)}
  }
  async function changeRoomStatus(room,status) {
    try { await api.patch(`/rooms/${room.id}`,{status});setNotice(`Room ${room.room_number} updated.`);await load() }
    catch(e){setError(errorMessage(e))}
  }
  async function changeCleaningStatus(room,cleaning_status) {
    try { await api.patch(`/rooms/${room.id}`,{cleaning_status});setNotice(`Room ${room.room_number} cleaning status updated.`);await load() }
    catch(e){setError(errorMessage(e))}
  }
  async function deactivateType(type) {
    if(!window.confirm(`Deactivate ${type.name}? Existing records are preserved.`))return
    try{await api.delete(`/room-types/${type.id}`);setNotice(`${type.name} deactivated.`);await load()}catch(e){setError(errorMessage(e))}
  }
  return <>
    <div className="page-heading"><div><span className="eyebrow">PROPERTY SETUP</span><h1>Room inventory</h1><p>Manage categories and the physical rooms in your hotel.</p></div><button className="btn-primary compact" onClick={()=>setModal(tab==='rooms'?'room':'type')}><Plus size={16}/> Add {tab==='rooms'?'room':'category'}</button></div>
    {error&&<div className="alert">{error}</div>}{notice&&<div className="notice">{notice}</div>}
    <div className="tabs"><button className={tab==='rooms'?'active':''} onClick={()=>setTab('rooms')}>Physical rooms ({rooms.length})</button><button className={tab==='types'?'active':''} onClick={()=>setTab('types')}>Room categories ({types.length})</button><button className="refresh" onClick={load}><RefreshCw size={15}/> Refresh</button></div>
    {tab==='rooms'?<section className="panel"><div className="table-wrap"><table><thead><tr><th>Room</th><th>Category</th><th>Floor</th><th>Availability</th><th>Cleaning</th><th>Action</th></tr></thead><tbody>{rooms.map(r=><tr key={r.id}><td><b>{r.room_number}</b></td><td>{r.room_type_name}</td><td>{r.floor||'—'}</td><td><span className={`status ${r.status}`}>{r.status}</span></td><td><select value={r.cleaning_status||'clean'} onChange={e=>changeCleaningStatus(r,e.target.value)}><option value="clean">Clean</option><option value="dirty">Dirty</option><option value="inspected">Inspected</option></select></td><td>{r.status==='available'?<button className="text-action" onClick={()=>changeRoomStatus(r,'maintenance')}>Mark maintenance</button>:r.status==='maintenance'?<button className="text-action" onClick={()=>changeRoomStatus(r,'available')}>Mark available</button>:<span>—</span>}</td></tr>)}</tbody></table></div>{!rooms.length&&<div className="empty">No rooms yet. Add a physical room to start managing inventory.</div>}</section>:<section className="panel"><div className="table-wrap"><table><thead><tr><th>Category</th><th>Room details</th><th>Capacity</th><th>Base price / night</th><th>Status</th><th>Action</th></tr></thead><tbody>{types.map(t=><tr key={t.id}><td><b>{t.name}</b><small className="cell-sub">{t.description}</small></td><td>{[t.bed_type,t.room_size_sqft?`${t.room_size_sqft} sq ft`:null].filter(Boolean).join(' · ')||'—'}<small className="cell-sub">{(t.amenities||[]).join(', ')}</small></td><td>{t.max_adults} adults · {t.max_children} children</td><td>₹{Number(t.base_price).toFixed(2)}</td><td><span className={`status ${t.is_active?'available':'inactive'}`}>{t.is_active?'active':'inactive'}</span></td><td>{t.is_active&&<button className="text-action danger-text" onClick={()=>deactivateType(t)}>Deactivate</button>}</td></tr>)}</tbody></table></div>{!types.length&&<div className="empty">No categories yet. Add Standard, Deluxe, Suite, etc.</div>}</section>}
    {modal&&<div className="modal-backdrop" onMouseDown={e=>{if(e.target===e.currentTarget)setModal('')}}><form className="modal" onSubmit={modal==='type'?createType:createRoom}>
      <div className="modal-head"><h2>{modal==='type'?'New room category':'Add physical room'}</h2><button type="button" className="icon-button" onClick={()=>setModal('')}><X/></button></div>
      {modal==='type'?<>
        <label>Category name<input required minLength="2" value={typeForm.name} onChange={e=>setTypeForm(f=>({...f,name:e.target.value}))} placeholder="Deluxe Room"/></label>
        <label>Description<textarea value={typeForm.description} onChange={e=>setTypeForm(f=>({...f,description:e.target.value}))}/></label>
        <label>Room photo upload<input type="file" accept="image/jpeg,image/png,image/webp,image/avif" onChange={e=>{const f=e.target.files?.[0]||null;setTypeImageFile(f);setTypeImagePreview(f?URL.createObjectURL(f):"")}}/></label>{typeImagePreview && <img src={typeImagePreview} alt="Room preview" style={{width:"100%",maxHeight:190,objectFit:"cover",borderRadius:12}}/>}
        <div className="form-row"><label>Bed type<input value={typeForm.bed_type} onChange={e=>setTypeForm(f=>({...f,bed_type:e.target.value}))} placeholder="King / Queen / Twin"/></label><label>Room size (sq ft)<input type="number" min="1" value={typeForm.room_size_sqft} onChange={e=>setTypeForm(f=>({...f,room_size_sqft:e.target.value}))}/></label></div>
        <label>Amenities (one per line)<textarea rows="3" value={typeForm.amenities} onChange={e=>setTypeForm(f=>({...f,amenities:e.target.value}))} placeholder="Air conditioning&#10;Wi-Fi&#10;Television"/></label>
        <div className="form-row"><label>Max adults<input type="number" min="1" max="20" required value={typeForm.max_adults} onChange={e=>setTypeForm(f=>({...f,max_adults:e.target.value}))}/></label><label>Max children<input type="number" min="0" max="20" required value={typeForm.max_children} onChange={e=>setTypeForm(f=>({...f,max_children:e.target.value}))}/></label></div>
        <label>Base price per night (INR)<input type="number" min="0.01" step="0.01" required value={typeForm.base_price} onChange={e=>setTypeForm(f=>({...f,base_price:e.target.value}))}/></label>
      </>:<>
        <label>Room category<select required value={roomForm.room_type_id} onChange={e=>setRoomForm(f=>({...f,room_type_id:e.target.value}))}><option value="">Choose category</option>{types.filter(t=>t.is_active).map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></label>
        <label>Room number<input required value={roomForm.room_number} onChange={e=>setRoomForm(f=>({...f,room_number:e.target.value}))} placeholder="101"/></label>
        <label>Floor / block<input value={roomForm.floor} onChange={e=>setRoomForm(f=>({...f,floor:e.target.value}))} placeholder="1st Floor"/></label>
      </>}
      <button className="btn-primary" disabled={busy}>{busy?'Saving…':'Save'}</button>
    </form></div>}
  </>
}
