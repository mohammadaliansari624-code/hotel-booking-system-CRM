import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import {
  Hotel, CalendarDays, Users, CheckCircle2, RefreshCw, MapPin, Phone,
  Mail, Wifi, Utensils, Sparkles, ArrowRight, ShieldCheck, Search,
} from 'lucide-react'
import api, { errorMessage } from '../lib/api'

function loadRazorpay() {
  return new Promise((resolve) => {
    if (window.Razorpay) return resolve(true)
    const script = document.createElement('script')
    script.src = 'https://checkout.razorpay.com/v1/checkout.js'
    script.onload = () => resolve(true)
    script.onerror = () => resolve(false)
    document.body.appendChild(script)
  })
}
const safeImage = value => { if (typeof value !== 'string') return ''; try { const url = new URL(value, window.location.origin); return url.protocol === 'https:' || (url.protocol === 'http:' && ['localhost','127.0.0.1'].includes(url.hostname)) ? url.href : '' } catch { return '' } }
const money = value => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(Number(value || 0))


const DEFAULT_HOTEL_FAQS = [
  { question: 'How can I check room availability?', answer: 'Use the booking form on this website to select your check-in date, check-out date and number of guests. Available rooms and current rates will be shown when the hotel booking system returns matching inventory.' },
  { question: 'How do I book a room directly?', answer: 'Choose your dates and guests, review the available room options, select a room and complete the guest details. Follow the payment option shown during checkout to submit your reservation.' },
  { question: 'Can I see room prices before booking?', answer: 'Yes. Search for your dates to see the rates returned by the hotel booking system. Rates may vary by date, room type, occupancy, taxes and selected offers.' },
  { question: 'Can I request a special room preference?', answer: 'You can contact the hotel team with your request. Special preferences are subject to availability and are not guaranteed until confirmed by the hotel.' },
  { question: 'How can I modify or cancel a reservation?', answer: 'Use the My Bookings section with your booking reference and the mobile number used at booking. You can submit a cancellation request where supported; the hotel will review it under its applicable policy.' },
  { question: 'What payment options are available?', answer: 'Available payment options are displayed during booking. Online payment is offered when enabled by the hotel; pay-at-hotel is available when configured.' },
  { question: 'How can I contact the hotel?', answer: 'Use the phone number, email address or contact details shown on this website to speak with the hotel team about your stay.' },
  { question: 'Are early check-in and late check-out available?', answer: 'Early check-in and late check-out depend on room availability and hotel policy. Please contact the hotel directly to request either service.' },
]

export default function PublicHotel() {
  const { slug } = useParams()
  const [dates, setDates] = useState({ check_in: '', check_out: '', adults: 2, children: 0 })
  const [availability, setAvailability] = useState([])
  const [hotel, setHotel] = useState(null)
  const [selected, setSelected] = useState(null)
  const [guest, setGuest] = useState({ guest_name: '', guest_email: '', guest_phone: '', whatsapp_opt_in: false, marketing_opt_in: false, coupon_code: '', payment_method: 'pay_at_hotel' })
  const [booking, setBooking] = useState(null)
  const [paymentStatus, setPaymentStatus] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [lookup, setLookup] = useState({ reference: '', phone: '' })
  const [lookupResult, setLookupResult] = useState(null)
  const [lookupError, setLookupError] = useState('')
  const [menuItems, setMenuItems] = useState([])
  const [diningForm, setDiningForm] = useState({ guest_name: '', guest_phone: '', guest_email: '', reservation_date: '', reservation_time: '19:00', party_size: 2, special_request: '', whatsapp_opt_in: false })
  const [diningStatus, setDiningStatus] = useState('')
  const [cancellationReason, setCancellationReason] = useState('')
  const [cancellationStatus, setCancellationStatus] = useState('')
  const today = new Date().toISOString().slice(0, 10)
  const hotelSlug = slug || hotel?.slug

  useEffect(() => {
    const hotelName = hotel?.name || 'Hotel'
    const location = hotel?.address ? ` in ${hotel.address}` : ''
    const title = `${hotelName} | Official Website & Direct Room Booking`
    const description = (hotel?.description || hotel?.tagline || `Explore rooms, amenities, dining and offers at ${hotelName}${location}. Check live availability, compare room rates and book your stay directly.`).replace(/\s+/g, ' ').slice(0, 300)
    const canonicalUrl = `${window.location.origin}${slug ? `/hotel/${slug}` : '/'}`
    const image = safeImage(hotel?.hero_image_url) || 'https://images.unsplash.com/photo-1542314831-068cd1dbfeeb?auto=format&fit=crop&w=1200&q=85'
    document.title = title
    const setMeta = (selector, attr, value, create) => {
      let node = document.head.querySelector(selector)
      if (!node) { node = document.createElement('meta'); Object.entries(create || {}).forEach(([k,v])=>node.setAttribute(k,v)); document.head.appendChild(node) }
      node.setAttribute(attr, value)
    }
    setMeta('meta[name="description"]','content',description,{name:'description'})
    setMeta('meta[name="robots"]','content','index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1',{name:'robots'})
    setMeta('meta[name="theme-color"]','content','#f4f0e8',{name:'theme-color'})
    setMeta('meta[property="og:type"]','content','website',{'property':'og:type'})
    setMeta('meta[property="og:title"]','content',title,{'property':'og:title'})
    setMeta('meta[property="og:description"]','content',description,{'property':'og:description'})
    setMeta('meta[property="og:url"]','content',canonicalUrl,{'property':'og:url'})
    setMeta('meta[property="og:image"]','content',image,{'property':'og:image'})
    setMeta('meta[name="twitter:card"]','content','summary_large_image',{name:'twitter:card'})
    setMeta('meta[name="twitter:title"]','content',title,{name:'twitter:title'})
    setMeta('meta[name="twitter:description"]','content',description,{name:'twitter:description'})
    setMeta('meta[name="twitter:image"]','content',image,{name:'twitter:image'})
    let canonical = document.head.querySelector('link[rel="canonical"]')
    if (!canonical) { canonical=document.createElement('link');canonical.rel='canonical';document.head.appendChild(canonical) }
    canonical.href=canonicalUrl
    const address = hotel?.address || ''
    const telephone = hotel?.phone || undefined
    const email = hotel?.email || undefined
    const structured = {
      '@context':'https://schema.org',
      '@type':'Hotel',
      name:hotelName,
      description,
      url:canonicalUrl,
      image:[image,...(hotel?.gallery_images || []).filter(Boolean).slice(0,8)],
      address: address ? {'@type':'PostalAddress','streetAddress':address} : undefined,
      telephone,email,
      priceRange:'₹₹',
      amenityFeature:(hotel?.amenities || []).map(name=>({'@type':'LocationFeatureSpecification',name,value:true})),
      containsPlace:(hotel?.room_types || []).map(room=>({'@type':'HotelRoom','name':room.name || room.room_type_name,'description':room.description,'image':room.image_url ? [room.image_url] : undefined})),
    }
    const clean = value => JSON.parse(JSON.stringify(value,(_,v)=>v===undefined?undefined:v))
    let ld=document.getElementById('bookflow-hotel-jsonld')
    if(!ld){ld=document.createElement('script');ld.id='bookflow-hotel-jsonld';ld.type='application/ld+json';document.head.appendChild(ld)}
    ld.textContent=JSON.stringify(clean(structured))
    return () => { /* Keep canonical metadata available while the public page is mounted. */ }
  }, [hotel, slug])

  useEffect(() => {
    const selectors = ['#top', '#about', '#rooms', '#dining', '#amenities', '#gallery', '#contact']
    const targets = selectors.map(selector => document.querySelector(selector)).filter(Boolean)
    if (!targets.length) return
    const observer = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('scene-in-view')
        }
      })
    }, { threshold: 0.35 })
    targets.forEach((target, index) => {
      target.classList.add('cinematic-scene')
      target.dataset.scene = String(index)
      observer.observe(target)
    })
    return () => observer.disconnect()
  }, [hotel, availability.length, selected, menuItems.length])

  useEffect(() => {
    api.get(slug ? `/hotels/public/${slug}` : '/hotels/public').then(async r => { setHotel(r.data); try { const menu = await api.get(`/public/hotels/${r.data.slug}/dining/menu`); setMenuItems(menu.data) } catch { setMenuItems([]) } }).catch(err => setError(errorMessage(err)))
  }, [slug])

  async function search(e) {
    e.preventDefault()
    setError(''); setBooking(null); setSelected(null); setAvailability([]);
    if (!hotelSlug) { setError('Hotel website is not initialized yet.'); return }
    setBusy(true)
    try {
      const r = await api.get(`/public/hotels/${hotelSlug}/availability`, { params: dates })
      setAvailability(r.data)
      if (!r.data.length) setError('No rooms are available for those dates.')
    } catch (err) { setError(errorMessage(err)) } finally { setBusy(false) }
  }

  async function waitForPaymentConfirmation(reference) {
    setPaymentStatus('Payment received by checkout. Waiting for server confirmation…')
    for (let attempt = 0; attempt < 12; attempt += 1) {
      await new Promise(resolve => setTimeout(resolve, 2500))
      try {
        const result = await api.get(`/public/hotels/${hotelSlug}/reservations/${reference}/payment-status`)
        if (result.data.payment_status === 'success' && result.data.status === 'confirmed') {
          setBooking(current => ({ ...current, status: 'confirmed' }))
          setPaymentStatus('Payment confirmed. Your reservation is confirmed.')
          return
        }
        if (result.data.status === 'cancelled') {
          setPaymentStatus('The booking hold expired. Please search again and create a new booking.')
          return
        }
      } catch { /* transient status lookup; continue polling */ }
    }
    setPaymentStatus('Payment confirmation is still pending. Do not pay again. Keep your booking reference and contact the property if this does not update.')
  }

  async function startOnlinePayment(createdBooking) {
    const loaded = await loadRazorpay()
    if (!loaded) throw new Error('Could not load Razorpay Checkout. Check your connection and retry.')
    const { data: order } = await api.post(`/public/hotels/${hotelSlug}/reservations/${createdBooking.booking_reference}/payment-order`)
    const checkout = new window.Razorpay({
      key: order.key_id,
      amount: order.amount,
      currency: order.currency,
      name: hotel?.name || 'Hotel',
      description: `Reservation ${createdBooking.booking_reference}`,
      order_id: order.order_id,
      prefill: { name: guest.guest_name, email: guest.guest_email, contact: guest.guest_phone },
      notes: { booking_reference: createdBooking.booking_reference },
      theme: { color: '#137e70' },
      handler: async () => { await waitForPaymentConfirmation(createdBooking.booking_reference) },
      modal: { ondismiss: () => setPaymentStatus('Checkout closed. Your room is held temporarily; you can retry payment while the hold is active.') },
    })
    checkout.on('payment.failed', (response) => {
      setPaymentStatus(response?.error?.description || 'Payment failed. You can retry while your room hold is active.')
    })
    checkout.open()
  }

  async function reserve(e) {
    e.preventDefault()
    setError(''); setPaymentStatus('');
    if (!hotelSlug) { setError('Hotel website is not initialized yet.'); return }
    setBusy(true)
    try {
      const { data } = await api.post(`/public/hotels/${hotelSlug}/reservations`, {
        ...guest, guest_email: guest.guest_email.trim() || null,
        room_type_id: selected.room_type_id,
        check_in: dates.check_in, check_out: dates.check_out,
        adults: Number(dates.adults), children: Number(dates.children), coupon_code: guest.coupon_code.trim() || null,
      })
      setBooking(data); setAvailability([])
      if (guest.payment_method === 'online') {
        try { await startOnlinePayment(data) }
        catch (err) { setPaymentStatus(errorMessage(err)); }
      }
    } catch (err) { setError(errorMessage(err)) } finally { setBusy(false) }
  }

  async function retryPayment() {
    if (!booking) return
    setBusy(true); setPaymentStatus('')
    try { await startOnlinePayment(booking) }
    catch (err) { setPaymentStatus(errorMessage(err)) }
    finally { setBusy(false) }
  }

  async function findBooking(e) {
    e.preventDefault(); setLookupError(''); setLookupResult(null)
    if (!hotelSlug) { setLookupError('Hotel website is not initialized yet.'); return }
    try {
      const { data } = await api.get(`/public/hotels/${hotelSlug}/reservations/${encodeURIComponent(lookup.reference.trim())}`, { params: { phone: lookup.phone.trim() } })
      setLookupResult(data)
    } catch (err) { setLookupError(errorMessage(err)) }
  }

  async function requestCancellation(e) {
    e.preventDefault(); setCancellationStatus('')
    try {
      const { data } = await api.post(`/public/hotels/${hotelSlug}/reservations/${encodeURIComponent(lookup.reference.trim())}/cancellation-requests`, { phone: lookup.phone.trim(), reason: cancellationReason })
      setCancellationStatus(data.message)
    } catch (err) { setCancellationStatus(errorMessage(err)) }
  }

  async function reserveDining(e) {
    e.preventDefault(); setDiningStatus('')
    try {
      const { data } = await api.post(`/public/hotels/${hotelSlug}/dining/reservations`, { ...diningForm, guest_email: diningForm.guest_email.trim() || null, party_size: Number(diningForm.party_size) })
      setDiningStatus(data.message)
      setDiningForm(v => ({ ...v, special_request: '', whatsapp_opt_in: false }))
    } catch (err) { setDiningStatus(errorMessage(err)) }
  }

  const heroFallback = "https://images.unsplash.com/photo-1542314831-068cd1dbfeeb?auto=format&fit=crop&w=2400&q=88"
  const heroStyle = {
    backgroundImage: `linear-gradient(90deg,rgba(17,16,14,.72),rgba(17,16,14,.18) 62%,rgba(17,16,14,.10)),linear-gradient(0deg,rgba(17,16,14,.42),transparent 42%),url("${safeImage(hotel?.hero_image_url) || heroFallback}")`
  }

  return <div className="hotel-site">
    <header className="hotel-nav cinematic-nav">
      <a href="#top" className="cinematic-brand"><span>{hotel?.name || 'YOUR HOTEL'}</span><small>H O S P I T A L I T Y  ·  E X P E R I E N C E</small></a>
      <div className="cinematic-nav-actions"><a className="cinematic-reserve" href="#booking">RESERVE</a></div>
    </header>
    <a href="#top" className="cinematic-medallion" aria-label="Back to beginning"><span>{hotel?.name || 'STAY'}</span><small>EST. · HOSPITALITY</small></a>

    <section id="top" className="hotel-hero" style={heroStyle}>
      <div className="hotel-hero-copy">
        <span className="hotel-kicker">A STAY TO REMEMBER · ARRIVE, UNWIND, BELONG</span>
        <h1>{hotel?.name || 'Welcome to your next stay'}</h1>
        <p className="hotel-tagline">{hotel?.tagline || 'Comfort, thoughtful hospitality and a place to feel at home.'}</p>
        {hotel?.description && <p className="hotel-description">{hotel.description}</p>}
        <a className="hotel-primary-link" href="#booking">Check availability <ArrowRight size={17}/></a>
      </div>
      <div className="hero-trust"><span>AN EXPERIENCE THAT UNFOLDS WITH THE DAY</span><span>SCROLL TO EXPLORE ↓</span></div>
      <div className="cinematic-hero-caption"><span>01 — ARRIVAL</span><b>THE ART OF STAYING</b><small>SCROLL TO BEGIN THE EXPERIENCE</small></div>
    </section>

    <section id="booking" className="booking-strip">
      <div><span className="hotel-kicker">PLAN YOUR STAY</span><h2>Find the right room for your dates</h2></div>
      <form className="hotel-search-form" onSubmit={search}>
        <label><span>Check-in</span><input type="date" required min={today} value={dates.check_in} onChange={e=>setDates(d=>({...d,check_in:e.target.value}))}/></label>
        <label><span>Check-out</span><input type="date" required min={dates.check_in||today} value={dates.check_out} onChange={e=>setDates(d=>({...d,check_out:e.target.value}))}/></label>
        <label><span>Adults</span><input type="number" min="1" max="20" value={dates.adults} onChange={e=>setDates(d=>({...d,adults:e.target.value}))}/></label>
        <label><span>Children</span><input type="number" min="0" max="20" value={dates.children} onChange={e=>setDates(d=>({...d,children:e.target.value}))}/></label>
        <button className="hotel-primary-link" disabled={busy}>{busy ? 'Checking…' : 'Check rooms'}</button>
      </form>
    </section>

    {error && <div className="hotel-alert" role="alert">{error}</div>}
    {booking && <section className="hotel-booking-result">
      <CheckCircle2 size={36}/><div><span className="hotel-kicker">RESERVATION</span><h2>{booking.status === 'confirmed' ? 'Your stay is confirmed' : 'Your reservation has been created'}</h2><p>Reference <b>{booking.booking_reference}</b> · Room {booking.assigned_room_number} · {booking.check_in} to {booking.check_out}</p><p>Subtotal {money(booking.subtotal_amount)} · Discount {money(booking.discount_amount)} · GST {money(booking.tax_amount)} · Total {money(booking.total_amount)} · Status: {booking.status}</p>{paymentStatus && <p role="status">{paymentStatus}</p>}{booking.payment_method === 'online' && booking.status !== 'confirmed' && <button className="btn-secondary" disabled={busy} onClick={retryPayment}><RefreshCw size={16}/> Retry payment</button>}</div>
    </section>}

    <main className="hotel-main">
      {availability.length > 0 && <section id="rooms" className="hotel-section">
        <div className="section-heading"><div><span className="hotel-kicker">AVAILABLE FOR YOUR DATES</span><h2>Rooms & suites</h2><p>Live availability and rates from the hotel's booking system.</p></div></div>
        <div className="hotel-room-grid">{availability.map(room=><article className={`hotel-room-card ${selected?.room_type_id===room.room_type_id?'selected':''}`} key={room.room_type_id}>
          {safeImage(room.image_url) ? <img src={safeImage(room.image_url)} alt={room.room_type_name}/> : <div className="room-image-placeholder" role="img" aria-label={`${room.room_type_name} room photograph`}><span>ROOM PHOTOGRAPH</span></div>}
          <div className="hotel-room-body"><span className="hotel-kicker">{room.available_rooms} ROOMS AVAILABLE</span><h3>{room.room_type_name}</h3><p>{room.description || 'A comfortable room designed for your stay.'}</p><div className="room-facts"><span>{room.max_adults} adults · {room.max_children} children</span>{room.bed_type && <span>{room.bed_type}</span>}{room.room_size_sqft && <span>{room.room_size_sqft} sq ft</span>}</div>{room.amenities?.length>0 && <div className="room-amenities">{room.amenities.slice(0,5).map(a=><span key={a}>{a}</span>)}</div>}
          <div className="room-card-footer"><div><b>{money(room.price_per_night)}</b><small>per night</small></div><button className="hotel-primary-link" type="button" onClick={()=>{setSelected(room);document.getElementById('guest-details')?.scrollIntoView({behavior:'smooth'})}}>{selected?.room_type_id===room.room_type_id?'Selected':'Choose room'}</button></div></div>
        </article>)}</div>
      </section>}

      {selected && <section id="guest-details" className="hotel-section guest-booking-panel"><div><span className="hotel-kicker">COMPLETE YOUR RESERVATION</span><h2>Guest details</h2><p>{selected.room_type_name} · {dates.check_in} to {dates.check_out}</p></div>
        <form className="hotel-guest-form" onSubmit={reserve}>
          <label>Full name<input required minLength="2" value={guest.guest_name} onChange={e=>setGuest(g=>({...g,guest_name:e.target.value}))}/></label>
          <label>Email address<input type="email" value={guest.guest_email} onChange={e=>setGuest(g=>({...g,guest_email:e.target.value}))}/></label>
          <label>Mobile number<input required minLength="7" value={guest.guest_phone} onChange={e=>setGuest(g=>({...g,guest_phone:e.target.value}))}/></label>
          <label>Coupon code (optional)<input value={guest.coupon_code} onChange={e=>setGuest(g=>({...g,coupon_code:e.target.value.toUpperCase()}))} placeholder="WELCOME10"/></label>
          <label>Payment method<select value={guest.payment_method} onChange={e=>setGuest(g=>({...g,payment_method:e.target.value}))}><option value="pay_at_hotel">Pay at hotel</option><option value="online">Pay online (Razorpay)</option></select></label>
          <label className="hotel-consent"><input type="checkbox" checked={guest.marketing_opt_in} onChange={e=>setGuest(g=>({...g,marketing_opt_in:e.target.checked}))}/> I agree to receive promotional offers and marketing updates. I can unsubscribe anytime.</label>
          <label className="hotel-consent"><input type="checkbox" checked={guest.whatsapp_opt_in} onChange={e=>setGuest(g=>({...g,whatsapp_opt_in:e.target.checked}))}/> I agree to receive transactional booking updates on WhatsApp. Marketing messages require separate consent.</label>
          <button className="hotel-primary-link" disabled={busy}>{busy?'Processing…':guest.payment_method==='online'?'Continue to secure payment':'Confirm reservation'}</button>
        </form>
      </section>}

      <section id="about" className="hotel-section hotel-about">
        <div><span className="hotel-kicker">WELCOME</span><h2>About {hotel?.name || 'the hotel'}</h2><p>{hotel?.about_text || hotel?.description || 'Discover the property, explore available rooms and contact the hotel team for details about your stay.'}</p>{hotel?.address && <p className="contact-line"><MapPin size={17}/>{hotel.address}</p>}</div>
        <div className="about-highlight"><Sparkles size={26}/><h3>Book direct</h3><p>Check live room availability, see current rates and send your reservation directly to the hotel.</p></div>
      </section>

      <section id="amenities" className="hotel-section">
        <div className="section-heading"><div><span className="hotel-kicker">YOUR COMFORT</span><h2>Amenities & facilities</h2><p>Facilities listed here are provided by the hotel.</p></div></div>
        {hotel?.amenities?.length ? <div className="amenity-grid">{hotel.amenities.map(item=><div className="amenity-item" key={item}><CheckCircle2 size={17}/>{item}</div>)}</div> : <p className="hotel-muted">Please contact the hotel for its current facilities and services.</p>}
      </section>

      <section id="dining" className="hotel-section dining-section"><div className="dining-icon"><Utensils size={30}/></div><div><span className="hotel-kicker">FOOD & HOSPITALITY</span><h2>Dining</h2><p>{hotel?.dining_description || 'Explore the restaurant menu and request a table.'}</p>{hotel?.phone && <a href={`tel:${hotel.phone}`} className="inline-contact"><Phone size={15}/> Contact the hotel</a>}</div>
        {menuItems.length > 0 && <div className="simple-card-grid">{menuItems.map(item=><article className="simple-info-card" key={item.id}>{safeImage(item.image_url) && <img src={safeImage(item.image_url)} alt={item.name} loading="lazy"/>}<b>{item.name}</b><p>{item.description}</p><small>{item.category} · {item.is_vegetarian ? 'Vegetarian' : 'Non-vegetarian'}</small><strong>{money(item.price)}</strong></article>)}</div>}
        <form className="hotel-guest-form" onSubmit={reserveDining}><h3>Request a dining table</h3><label>Name<input required value={diningForm.guest_name} onChange={e=>setDiningForm(v=>({...v,guest_name:e.target.value}))}/></label><label>Phone<input required value={diningForm.guest_phone} onChange={e=>setDiningForm(v=>({...v,guest_phone:e.target.value}))}/></label><label>Email<input type="email" value={diningForm.guest_email} onChange={e=>setDiningForm(v=>({...v,guest_email:e.target.value}))}/></label><label>Date<input type="date" min={today} required value={diningForm.reservation_date} onChange={e=>setDiningForm(v=>({...v,reservation_date:e.target.value}))}/></label><label>Time<input type="time" required value={diningForm.reservation_time} onChange={e=>setDiningForm(v=>({...v,reservation_time:e.target.value}))}/></label><label>Guests<input type="number" min="1" max="30" required value={diningForm.party_size} onChange={e=>setDiningForm(v=>({...v,party_size:e.target.value}))}/></label><label className="hotel-consent"><input type="checkbox" checked={diningForm.whatsapp_opt_in} onChange={e=>setDiningForm(v=>({...v,whatsapp_opt_in:e.target.checked}))}/> Send dining reservation updates on WhatsApp</label><label>Special request<textarea value={diningForm.special_request} onChange={e=>setDiningForm(v=>({...v,special_request:e.target.value}))}/></label><button className="hotel-primary-link">Request table</button>{diningStatus && <p role="status">{diningStatus}</p>}</form>
      </section>

      <section id="offers" className="hotel-section">
        <div className="section-heading"><div><span className="hotel-kicker">SPECIAL EXPERIENCES</span><h2>Offers & packages</h2></div></div>
        {hotel?.offers?.length ? <div className="simple-card-grid">{hotel.offers.map((offer,i)=><article className="simple-info-card" key={`${offer}-${i}`}><Sparkles size={20}/><p>{offer}</p></article>)}</div> : <p className="hotel-muted">No active offers have been published. Check back or contact the hotel.</p>}
      </section>

      <section id="gallery" className="hotel-section">
        <div className="section-heading"><div><span className="hotel-kicker">A CLOSER LOOK</span><h2>Gallery</h2></div></div>
        {hotel?.gallery_images?.length ? <div className="hotel-gallery">{hotel.gallery_images.map((url,i)=>safeImage(url)&&<a href={safeImage(url)} target="_blank" rel="noreferrer" key={`${url}-${i}`}><img src={safeImage(url)} alt={`${hotel?.name || 'Hotel'} gallery ${i+1}`} loading="lazy"/></a>)}</div> : <div className="hotel-gallery hotel-gallery-default">
          <a href="https://images.unsplash.com/photo-1571896349842-33c89424de2d?auto=format&fit=crop&w=1600&q=85" target="_blank" rel="noreferrer"><img src="https://images.unsplash.com/photo-1571896349842-33c89424de2d?auto=format&fit=crop&w=1000&q=85" alt="Luxury resort swimming pool" loading="lazy"/></a>
          <a href="https://images.unsplash.com/photo-1611892440504-42a792e24d32?auto=format&fit=crop&w=1200&q=85" target="_blank" rel="noreferrer"><img src="https://images.unsplash.com/photo-1611892440504-42a792e24d32?auto=format&fit=crop&w=800&q=85" alt="Elegant hotel bedroom" loading="lazy"/></a>
          <a href="https://images.unsplash.com/photo-1414235077428-338989a2e8c0?auto=format&fit=crop&w=1200&q=85" target="_blank" rel="noreferrer"><img src="https://images.unsplash.com/photo-1414235077428-338989a2e8c0?auto=format&fit=crop&w=800&q=85" alt="Fine dining restaurant" loading="lazy"/></a>
        </div>}
      </section>

      {hotel?.testimonials?.length>0 && <section className="hotel-section"><div className="section-heading"><div><span className="hotel-kicker">GUEST VOICES</span><h2>Guest experiences</h2></div></div><div className="simple-card-grid">{hotel.testimonials.map((item,i)=><blockquote className="testimonial-card" key={i}>“{item}”</blockquote>)}</div></section>}

      {hotel?.nearby_attractions?.length>0 && <section className="hotel-section"><div className="section-heading"><div><span className="hotel-kicker">EXPLORE THE AREA</span><h2>Nearby attractions</h2></div></div><div className="amenity-grid">{hotel.nearby_attractions.map(item=><div className="amenity-item" key={item}><MapPin size={17}/>{item}</div>)}</div></section>}

      <section id="faqs" className="hotel-section hotel-faq-section">
        <div className="section-heading"><div><span className="hotel-kicker">HELPFUL INFORMATION</span><h2>Frequently asked questions</h2><p>Useful answers to help you plan your stay.</p></div></div>
        <div className="faq-list">{(hotel?.faq_items?.length ? hotel.faq_items : DEFAULT_HOTEL_FAQS).map((item,i)=><details key={`${item.question}-${i}`}><summary>{item.question}</summary><p>{item.answer}</p></details>)}</div>
        <script type="application/ld+json" dangerouslySetInnerHTML={{__html:JSON.stringify({
          '@context':'https://schema.org','@type':'FAQPage',
          mainEntity:(hotel?.faq_items?.length ? hotel.faq_items : DEFAULT_HOTEL_FAQS).map(item=>({'@type':'Question',name:item.question,acceptedAnswer:{'@type':'Answer',text:item.answer}}))
        })}} />
      </section>

      <section className="hotel-section my-booking-section">
        <div><span className="hotel-kicker">MANAGE YOUR STAY</span><h2>My bookings</h2><p>Look up a reservation using your booking reference and the mobile number used at booking.</p></div>
        <form className="booking-lookup-form" onSubmit={findBooking}><label>Booking reference<input required value={lookup.reference} onChange={e=>setLookup(v=>({...v,reference:e.target.value.toUpperCase()}))} placeholder="BFXXXXXXXXXX"/></label><label>Mobile number<input required value={lookup.phone} onChange={e=>setLookup(v=>({...v,phone:e.target.value}))}/></label><button className="btn-secondary"><Search size={15}/> Find booking</button></form>
        {lookupError && <div className="hotel-alert">{lookupError}</div>}
        {lookupResult && <><div className="booking-lookup-result"><b>{lookupResult.booking_reference}</b><span>{lookupResult.check_in} → {lookupResult.check_out}</span><span>{money(lookupResult.total_amount)}</span><span className="status">{lookupResult.status}</span><span>Payment: {lookupResult.payment_status || 'unknown'}</span></div>{['confirmed','pending_payment'].includes(lookupResult.status) && <form className="booking-lookup-form" onSubmit={requestCancellation}><p>Cancellation requests are reviewed by the hotel. If payment was collected, refund eligibility and processing are handled by the hotel under its cancellation policy.</p><label>Cancellation reason (optional)<input value={cancellationReason} onChange={e=>setCancellationReason(e.target.value)}/></label><button className="btn-secondary">Request cancellation</button>{cancellationStatus && <p role="status">{cancellationStatus}</p>}</form>}</>}
      </section>

      <section id="contact" className="hotel-contact">
        <div><span className="hotel-kicker">WE ARE HERE TO HELP</span><h2>Plan your visit</h2><p>Contact the hotel team for special requests, directions and additional information.</p></div>
        <div className="contact-details">{hotel?.address && <p><MapPin size={18}/>{hotel.address}</p>}{hotel?.phone && <p><Phone size={18}/><a href={`tel:${hotel.phone}`}>{hotel.phone}</a></p>}{hotel?.email && <p><Mail size={18}/><a href={`mailto:${hotel.email}`}>{hotel.email}</a></p>}{hotel?.map_url && <a className="hotel-primary-link" href={hotel.map_url} target="_blank" rel="noreferrer">Open directions <ArrowRight size={16}/></a>}</div>
      </section>
    </main>
    <footer className="hotel-footer"><div className="hotel-brand"><span className="hotel-brand-mark"><Hotel size={20}/></span><span><b>{hotel?.name || 'Your Hotel'}</b><small>OFFICIAL WEBSITE</small></span></div><p>Direct reservations · Secure booking process</p><small>© {new Date().getFullYear()} {hotel?.name || 'Hotel'}. All rights reserved.</small><a className="cinematic-admin footer-admin-link" href="/login">Admin login</a></footer>
  </div>
}
