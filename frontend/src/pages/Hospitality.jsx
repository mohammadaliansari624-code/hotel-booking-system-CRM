import { useEffect, useState } from 'react'
import { Utensils, TicketPercent, CalendarCheck, Megaphone, Check, X } from 'lucide-react'
import api, { errorMessage } from '../lib/api'

export default function Hospitality() {
  const [menu, setMenu] = useState([])
  const [coupons, setCoupons] = useState([])
  const [dining, setDining] = useState([])
  const [cancellations, setCancellations] = useState([])
  const [notice, setNotice] = useState('')
  const [menuForm, setMenuForm] = useState({ name: '', description: '', category: 'Main course', price: '', is_vegetarian: false, is_available: true })
  const [couponForm, setCouponForm] = useState({ code: '', discount_type: 'percent', discount_value: '', min_booking_amount: '0', max_discount: '', usage_limit: '', is_active: true })
  const [campaign, setCampaign] = useState({ subject: '', message: '', channel: 'email' })
  const [menuImageFile, setMenuImageFile] = useState(null)
  const [menuImagePreview, setMenuImagePreview] = useState('')

  async function load() {
    try {
      const [m, c, d, r] = await Promise.all([api.get('/dining/menu'), api.get('/coupons'), api.get('/dining/reservations'), api.get('/cancellation-requests')])
      setMenu(m.data); setCoupons(c.data); setDining(d.data); setCancellations(r.data)
    } catch (err) { setNotice(errorMessage(err)) }
  }
  useEffect(() => { load() }, [])

  async function addMenu(e) {
    e.preventDefault(); setNotice('')
    try { let image_url = ''; if (menuImageFile) { const fd = new FormData(); fd.append('file', menuImageFile); fd.append('category','menu'); const uploaded = await api.post('/media/upload', fd, {headers:{'Content-Type':'multipart/form-data'}}); image_url = uploaded.data.url } await api.post('/dining/menu', { ...menuForm, image_url, price: Number(menuForm.price) }); setMenuImageFile(null); setMenuImagePreview(''); setMenuForm({ name: '', description: '', category: 'Main course', price: '', is_vegetarian: false, is_available: true }); await load(); setNotice('Menu item added.') }
    catch (err) { setNotice(errorMessage(err)) }
  }
  async function addCoupon(e) {
    e.preventDefault(); setNotice('')
    try { await api.post('/coupons', { ...couponForm, discount_value: Number(couponForm.discount_value), min_booking_amount: Number(couponForm.min_booking_amount || 0), max_discount: couponForm.max_discount ? Number(couponForm.max_discount) : null, usage_limit: couponForm.usage_limit ? Number(couponForm.usage_limit) : null }); setCouponForm({ code: '', discount_type: 'percent', discount_value: '', min_booking_amount: '0', max_discount: '', usage_limit: '', is_active: true }); await load(); setNotice('Coupon created.') }
    catch (err) { setNotice(errorMessage(err)) }
  }
  async function resolveCancellation(id, status) {
    try { await api.patch(`/cancellation-requests/${id}`, { status, resolution_note: status === 'approved' ? 'Cancellation approved. If payment was collected, process eligible refund from Payments.' : 'Please contact the hotel for assistance.' }); await load(); setNotice(`Cancellation ${status}.`) }
    catch (err) { setNotice(errorMessage(err)) }
  }
  async function updateDining(id, status) {
    try { await api.patch(`/dining/reservations/${id}`, null, { params: { status } }); await load() }
    catch (err) { setNotice(errorMessage(err)) }
  }
  async function sendCampaign(e) {
    e.preventDefault()
    try { const { data } = await api.post('/marketing/campaigns', campaign); setNotice(`${data.queued_messages} messages queued for consented guests.`) }
    catch (err) { setNotice(errorMessage(err)) }
  }

  return <div className="page-stack">
    <div className="page-heading"><div><span className="eyebrow">HOTEL OPERATIONS</span><h1>Dining, offers & guest requests</h1><p>Manage restaurant requests, coupons, cancellation approvals and consent-based campaigns.</p></div></div>
    {notice && <div className="notice-banner" role="status">{notice}</div>}
    <section className="panel"><h2><Utensils size={19}/> Dining menu</h2><form className="form-grid" onSubmit={addMenu}><label>Dish name<input required value={menuForm.name} onChange={e=>setMenuForm(v=>({...v,name:e.target.value}))}/></label><label>Category<input value={menuForm.category} onChange={e=>setMenuForm(v=>({...v,category:e.target.value}))}/></label><label>Price (INR)<input type="number" min="0" step="0.01" required value={menuForm.price} onChange={e=>setMenuForm(v=>({...v,price:e.target.value}))}/></label><label>Description<input value={menuForm.description} onChange={e=>setMenuForm(v=>({...v,description:e.target.value}))}/></label><label>Dish photo<input type="file" accept="image/jpeg,image/png,image/webp,image/avif" onChange={e=>{const f=e.target.files?.[0]||null;setMenuImageFile(f);setMenuImagePreview(f?URL.createObjectURL(f):"")}}/></label>{menuImagePreview && <img src={menuImagePreview} alt="Dish preview" style={{width:150,height:110,objectFit:"cover",borderRadius:10}}/>}<label className="checkbox-label"><input type="checkbox" checked={menuForm.is_vegetarian} onChange={e=>setMenuForm(v=>({...v,is_vegetarian:e.target.checked}))}/> Vegetarian</label><button className="btn-primary">Add menu item</button></form><div className="data-list">{menu.map(item=><div className="data-row" key={item.id}><div style={{display:'flex',alignItems:'center',gap:10}}>{item.image_url && <img src={item.image_url} alt={item.name} style={{width:64,height:52,objectFit:'cover',borderRadius:8}}/>}<div><b>{item.name}</b><small>{item.category} · {item.is_vegetarian?'Vegetarian':'Non-vegetarian'}</small><label className="text-action">Change photo<input type="file" accept="image/jpeg,image/png,image/webp,image/avif" style={{display:'block',maxWidth:180}} onChange={async e=>{const f=e.target.files?.[0];if(!f)return;const fd=new FormData();fd.append('file',f);fd.append('category','menu');try{const up=await api.post('/media/upload',fd,{headers:{'Content-Type':'multipart/form-data'}});await api.patch(`/dining/menu/${item.id}`,{name:item.name,description:item.description,category:item.category,price:Number(item.price),image_url:up.data.url,is_vegetarian:item.is_vegetarian,is_available:item.is_available});load()}catch(err){setNotice(errorMessage(err))}}}/></label></div></div><strong>₹{Number(item.price).toFixed(2)}</strong><span>{item.is_available?'Available':'Hidden'}</span><button className="btn-secondary" onClick={async()=>{await api.patch(`/dining/menu/${item.id}`,{name:item.name,description:item.description,category:item.category,price:Number(item.price),image_url:item.image_url,is_vegetarian:item.is_vegetarian,is_available:!item.is_available});load()}}>{item.is_available?'Hide':'Publish'}</button><button className="btn-secondary" onClick={async()=>{if(confirm('Delete this menu item?')){await api.delete(`/dining/menu/${item.id}`);load()}}}>Delete</button></div>)}</div></section>
    <section className="panel"><h2><TicketPercent size={19}/> Coupons & discounts</h2><form className="form-grid" onSubmit={addCoupon}><label>Code<input required value={couponForm.code} onChange={e=>setCouponForm(v=>({...v,code:e.target.value.toUpperCase()}))}/></label><label>Discount type<select value={couponForm.discount_type} onChange={e=>setCouponForm(v=>({...v,discount_type:e.target.value}))}><option value="percent">Percentage</option><option value="fixed">Fixed amount</option></select></label><label>Discount value<input type="number" min="0.01" step="0.01" required value={couponForm.discount_value} onChange={e=>setCouponForm(v=>({...v,discount_value:e.target.value}))}/></label><label>Minimum booking (₹)<input type="number" min="0" value={couponForm.min_booking_amount} onChange={e=>setCouponForm(v=>({...v,min_booking_amount:e.target.value}))}/></label><label>Max discount (₹)<input type="number" min="0" value={couponForm.max_discount} onChange={e=>setCouponForm(v=>({...v,max_discount:e.target.value}))}/></label><label>Usage limit<input type="number" min="1" value={couponForm.usage_limit} onChange={e=>setCouponForm(v=>({...v,usage_limit:e.target.value}))}/></label><button className="btn-primary">Create coupon</button></form><div className="data-list">{coupons.map(c=><div className="data-row" key={c.id}><div><b>{c.code}</b><small>{c.discount_type==='percent'?`${c.discount_value}% off`:`₹${c.discount_value} off`} · Used {c.usage_count}{c.usage_limit?` / ${c.usage_limit}`:''}</small></div><span>{c.is_active?'Active':'Inactive'}</span><button className="btn-secondary" onClick={async()=>{await api.patch(`/coupons/${c.id}`,null,{params:{is_active:!c.is_active}});load()}}>{c.is_active?'Disable':'Enable'}</button></div>)}</div></section>
    <section className="panel"><h2><CalendarCheck size={19}/> Dining table requests</h2>{dining.length===0?<p>No table requests yet.</p>:dining.map(r=><div className="data-row" key={r.id}><div><b>{r.guest_name} · {r.party_size} guests</b><small>{r.reservation_date} at {r.reservation_time} · {r.guest_phone}</small></div><span>{r.status}</span>{r.status==='pending'&&<><button className="icon-action" title="Confirm" onClick={()=>updateDining(r.id,'confirmed')}><Check size={17}/></button><button className="icon-action" title="Cancel" onClick={()=>updateDining(r.id,'cancelled')}><X size={17}/></button></>}</div>)}</section>
    <section className="panel"><h2>Booking cancellation requests</h2>{cancellations.length===0?<p>No cancellation requests.</p>:cancellations.map(r=><div className="data-row" key={r.id}><div><b>{r.booking_reference} · {r.guest_name}</b><small>{r.guest_phone} · {r.reason||'No reason supplied'} · Payment: {r.payment_status}{r.payment_status==='success' ? ' — review refund in Payments after approval' : ''}</small></div><span>{r.status}</span>{r.status==='pending'&&<><button className="btn-primary" onClick={()=>resolveCancellation(r.id,'approved')}>Approve</button><button className="btn-secondary" onClick={()=>resolveCancellation(r.id,'rejected')}>Reject</button></>}</div>)}</section>
    <section className="panel"><h2><Megaphone size={19}/> Marketing campaign</h2><p>Campaigns are queued only for guests with recorded marketing consent. WhatsApp requires an approved marketing template configured in Meta.</p><form className="form-grid" onSubmit={sendCampaign}><label>Subject<input required value={campaign.subject} onChange={e=>setCampaign(v=>({...v,subject:e.target.value}))}/></label><label>Channel<select value={campaign.channel} onChange={e=>setCampaign(v=>({...v,channel:e.target.value}))}><option value="email">Email</option><option value="whatsapp">WhatsApp</option><option value="both">Both</option></select></label><label className="wide-field">Message<textarea required rows="4" value={campaign.message} onChange={e=>setCampaign(v=>({...v,message:e.target.value}))}/></label><button className="btn-primary">Queue campaign</button></form></section>
  </div>
}
