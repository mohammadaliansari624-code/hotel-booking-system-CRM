import { useEffect, useState } from 'react'
import api, { errorMessage } from '../lib/api'
import { Link } from 'react-router-dom'

export default function Settings() {
  const [profile, setProfile] = useState({name:'',email:'',phone:'',address:'',timezone:'Asia/Kolkata',tagline:'',description:'',hero_image_url:'',about_text:'',dining_description:'',map_url:'',gst_rate:0,gstin:''})
  const [websiteLists,setWebsiteLists] = useState({amenities:'',gallery_images:'',offers:'',testimonials:'',nearby_attractions:'',faq_items:''})
  const [integration, setIntegration] = useState({whatsapp_phone_number_id:'',whatsapp_business_account_id:'',whatsapp_booking_template_name:'',whatsapp_notification_template_name:'',whatsapp_marketing_template_name:'',whatsapp_template_language:'en',whatsapp_access_token:'',whatsapp_verify_token:'',razorpay_key_id:'',razorpay_key_secret:'',razorpay_webhook_secret:''})
  const [status,setStatus]=useState({})
  const [error,setError]=useState('')
  const [notice,setNotice]=useState('')
  const [heroFile,setHeroFile]=useState(null)
  const [galleryFiles,setGalleryFiles]=useState([])
  const [locationQuery,setLocationQuery]=useState('')
  useEffect(()=>{Promise.all([api.get('/hotel-settings/profile'),api.get('/hotel-settings/integrations')]).then(([p,i])=>{setProfile(p.data);setWebsiteLists({amenities:(p.data.amenities||[]).join('\n'),gallery_images:(p.data.gallery_images||[]).join('\n'),offers:(p.data.offers||[]).join('\n'),testimonials:(p.data.testimonials||[]).join('\n'),nearby_attractions:(p.data.nearby_attractions||[]).join('\n'),faq_items:(p.data.faq_items||[]).map(x=>`${x.question || ''} | ${x.answer || ''}`).join('\n')});setStatus(i.data);setIntegration(v=>({...v,whatsapp_phone_number_id:i.data.whatsapp_phone_number_id||'',whatsapp_business_account_id:i.data.whatsapp_business_account_id||'',whatsapp_booking_template_name:i.data.whatsapp_booking_template_name||'',whatsapp_notification_template_name:i.data.whatsapp_notification_template_name||'',whatsapp_marketing_template_name:i.data.whatsapp_marketing_template_name||'',whatsapp_template_language:i.data.whatsapp_template_language||'en',razorpay_key_id:i.data.razorpay_key_id||''}))}).catch(e=>setError(errorMessage(e)))},[])
  async function saveProfile(e){e.preventDefault();setError('');setNotice('');try{
    let hero_image_url = profile.hero_image_url || ''; if (heroFile) { const fd=new FormData(); fd.append('file',heroFile); fd.append('category','hero'); const up=await api.post('/media/upload',fd,{headers:{'Content-Type':'multipart/form-data'}}); hero_image_url=up.data.url }
    const uploadedGallery=[]; for (const file of galleryFiles) { const fd=new FormData(); fd.append('file',file); fd.append('category','gallery'); const up=await api.post('/media/upload',fd,{headers:{'Content-Type':'multipart/form-data'}}); uploadedGallery.push(up.data.url) }
    const lines = value => value.split('\n').map(x=>x.trim()).filter(Boolean)
    const faq_items = lines(websiteLists.faq_items).map(line=>{const [question,...rest]=line.split('|');return {question:question.trim(),answer:rest.join('|').trim()}}).filter(x=>x.question&&x.answer)
    await api.patch('/hotel-settings/profile',{...profile,hero_image_url,amenities:lines(websiteLists.amenities),gallery_images:[...lines(websiteLists.gallery_images),...uploadedGallery],offers:lines(websiteLists.offers),testimonials:lines(websiteLists.testimonials),nearby_attractions:lines(websiteLists.nearby_attractions),faq_items})
    setHeroFile(null);setGalleryFiles([]);setNotice('Hotel profile, photos and public website content saved.')
  }catch(e){setError(errorMessage(e))}}
  async function saveIntegrations(e){e.preventDefault();setError('');setNotice('');try{await api.put('/hotel-settings/integrations',{razorpay_key_id:integration.razorpay_key_id,razorpay_key_secret:integration.razorpay_key_secret,razorpay_webhook_secret:integration.razorpay_webhook_secret});const r=await api.get('/hotel-settings/integrations');setStatus(r.data);setIntegration(v=>({...v,whatsapp_access_token:'',whatsapp_verify_token:'',razorpay_key_secret:'',razorpay_webhook_secret:''}));setNotice('Integration settings saved. Secret values are encrypted and not shown again.')}catch(e){setError(errorMessage(e))}}
  return <><div className="page-heading"><div><span className="eyebrow">PROPERTY CONFIGURATION</span><h1>Hotel settings</h1><p>Manage your hotel profile, customer website content and provider connections.</p></div>{profile.slug && <Link className="btn-secondary compact" to={`/hotel/${profile.slug}`} target="_blank">Preview customer website</Link>}</div>
    {error&&<div className="alert">{error}</div>}{notice&&<div className="notice">{notice}</div>}
    <form className="panel settings-form" onSubmit={saveProfile}><h2>Hotel profile</h2><div className="settings-grid">
      <label>Hotel name<input required value={profile.name} onChange={e=>setProfile(v=>({...v,name:e.target.value}))}/></label>
      <label>Contact email<input type="email" value={profile.email||''} onChange={e=>setProfile(v=>({...v,email:e.target.value}))}/></label>
      <label>Phone<input value={profile.phone||''} onChange={e=>setProfile(v=>({...v,phone:e.target.value}))}/></label>
      <label>GST rate (%)<input type="number" min="0" max="28" step="0.01" value={profile.gst_rate ?? 0} onChange={e=>setProfile(v=>({...v,gst_rate:Number(e.target.value)}))}/></label>
      <label>GSTIN<input maxLength="20" value={profile.gstin||''} onChange={e=>setProfile(v=>({...v,gstin:e.target.value.toUpperCase()}))}/></label>
      <label>Timezone<input required value={profile.timezone} onChange={e=>setProfile(v=>({...v,timezone:e.target.value}))}/></label>
      <label className="wide">Address<textarea value={profile.address||''} onChange={e=>setProfile(v=>({...v,address:e.target.value}))}/></label>
      <label>Website tagline<input value={profile.tagline||''} onChange={e=>setProfile(v=>({...v,tagline:e.target.value}))} placeholder="A peaceful stay in the heart of the city"/></label>
      <label>Hero image upload<input type="file" accept="image/*" onChange={e=>setHeroFile(e.target.files?.[0]||null)}/>{profile.hero_image_url && <img src={profile.hero_image_url} alt="Current hero" style={{width:"100%",maxHeight:130,objectFit:"cover",borderRadius:8}}/>}</label>
      <label className="wide">Short website description<textarea rows="2" value={profile.description||''} onChange={e=>setProfile(v=>({...v,description:e.target.value}))}/></label>
      <label className="wide">About the hotel<textarea rows="3" value={profile.about_text||''} onChange={e=>setProfile(v=>({...v,about_text:e.target.value}))}/></label>
      <label className="wide">Dining & restaurant information<textarea rows="2" value={profile.dining_description||''} onChange={e=>setProfile(v=>({...v,dining_description:e.target.value}))}/></label>
      <label>Amenities (one per line)<textarea rows="4" value={websiteLists.amenities} onChange={e=>setWebsiteLists(v=>({...v,amenities:e.target.value}))} placeholder="Free Wi-Fi&#10;Parking&#10;Restaurant"/></label>
      <label>Upload gallery photos<input type="file" multiple accept="image/*" onChange={e=>setGalleryFiles(Array.from(e.target.files||[]))}/><small>{galleryFiles.length} new photo(s) selected · Existing gallery: {(profile.gallery_images||[]).length}</small></label>
      <label>Offers & packages (one per line)<textarea rows="3" value={websiteLists.offers} onChange={e=>setWebsiteLists(v=>({...v,offers:e.target.value}))}/></label>
      <label>Guest testimonials (one per line)<textarea rows="3" value={websiteLists.testimonials} onChange={e=>setWebsiteLists(v=>({...v,testimonials:e.target.value}))}/></label>
      <label>Nearby attractions (one per line)<textarea rows="3" value={websiteLists.nearby_attractions} onChange={e=>setWebsiteLists(v=>({...v,nearby_attractions:e.target.value}))}/></label>
      <label>FAQs (one per line: Question | Answer)<textarea rows="4" value={websiteLists.faq_items} onChange={e=>setWebsiteLists(v=>({...v,faq_items:e.target.value}))}/></label>
      <div className="wide"><label>Find hotel location on Google Maps<input value={locationQuery || profile.address || ""} onChange={e=>{setLocationQuery(e.target.value);setProfile(v=>({...v,address:e.target.value,map_url:"https://www.google.com/maps/search/?api=1&query="+encodeURIComponent(e.target.value)}))}} placeholder="Search hotel name, street, area or city"/></label><a href={"https://www.google.com/maps/search/?api=1&query="+encodeURIComponent(locationQuery||profile.address||"")} target="_blank" rel="noreferrer" className="btn-secondary compact">Choose / verify on Google Maps</a><small>Enter the exact place/address. Directions link is generated automatically; no map URL is required.</small></div>
    </div><button className="btn-primary">Save hotel profile & website content</button></form>
    <section className="panel settings-form"><h2>WhatsApp integration</h2><p className="muted">WhatsApp setup, Meta credentials, templates and automation are managed by the BookFlow AI team. Hotel staff can use WhatsApp features, but cannot configure API credentials here.</p><p className="muted">Integration status: {status.whatsapp_configured ? "Configured" : "Pending team setup"}</p></section><form className="panel settings-form" onSubmit={saveIntegrations}><h2>Razorpay</h2><p className="muted">Configured: {status.razorpay_configured?'Yes':'No'}. Use test credentials until sandbox verification is complete.</p><div className="settings-grid">
      <label>Key ID<input value={integration.razorpay_key_id} onChange={e=>setIntegration(v=>({...v,razorpay_key_id:e.target.value}))}/></label>
      <label>Key Secret<input type="password" autoComplete="new-password" value={integration.razorpay_key_secret} onChange={e=>setIntegration(v=>({...v,razorpay_key_secret:e.target.value}))} placeholder="Leave blank to keep existing secret"/></label>
      <label className="wide">Webhook Secret<input type="password" autoComplete="new-password" value={integration.razorpay_webhook_secret} onChange={e=>setIntegration(v=>({...v,razorpay_webhook_secret:e.target.value}))}/></label>
    </div><button className="btn-primary">Save integration settings</button></form>
  </>
}
