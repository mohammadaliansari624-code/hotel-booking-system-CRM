import { useEffect, useState } from 'react'
import api, { errorMessage } from '../lib/api'

export default function Inbox() {
  const [rows,setRows]=useState([])
  const [active,setActive]=useState(null)
  const [messages,setMessages]=useState([])
  const [text,setText]=useState('')
  const [templateName,setTemplateName]=useState('')
  const [templateLanguage,setTemplateLanguage]=useState('en')
  const [templateParams,setTemplateParams]=useState('')
  const [error,setError]=useState('')
  async function load(){try{const r=await api.get('/whatsapp-inbox/conversations');setRows(r.data);setError('')}catch(e){setError(errorMessage(e))}}
  useEffect(()=>{load();const timer=setInterval(load,15000);return()=>clearInterval(timer)},[])
  async function open(row){setActive(row);try{const r=await api.get(`/whatsapp-inbox/conversations/${row.id}/messages`);setMessages(r.data)}catch(e){setError(errorMessage(e))}}
  async function send(e){e.preventDefault();if(!active||!text.trim())return;try{await api.post(`/whatsapp-inbox/conversations/${active.id}/reply`,{text});setText('');await open(active)}catch(e){setError(errorMessage(e))}}
  async function setStatus(status){try{await api.patch(`/whatsapp-inbox/conversations/${active.id}?status=${status}`);setActive(v=>({...v,status}));await load()}catch(e){setError(errorMessage(e))}}
  async function sendTemplate(e){e.preventDefault();if(!active||!templateName.trim())return;try{await api.post(`/whatsapp-inbox/conversations/${active.id}/template`,{template_name:templateName,language_code:templateLanguage,body_parameters:templateParams?templateParams.split('|').map(v=>v.trim()):[]});setTemplateParams('');await open(active)}catch(e){setError(errorMessage(e))}}
  return <><div className="page-heading"><div><span className="eyebrow">CUSTOMER MESSAGES</span><h1>WhatsApp inbox</h1><p>Review inbound messages and reply from the connected hotel number.</p></div><button className="btn-secondary" onClick={load}>Refresh</button></div>
    {error&&<div className="alert">{error}</div>}
    <div className="inbox-layout"><section className="panel conversation-list"><h2>Conversations</h2>{rows.map(row=><button key={row.id} className={`conversation-item ${active?.id===row.id?'selected':''}`} onClick={()=>open(row)}><b>{row.customer_name||row.customer_phone}</b><small>{row.customer_phone}</small><span className="status">{row.status}</span></button>)}{!rows.length&&<div className="empty">No WhatsApp conversations yet.</div>}</section>
      <section className="panel conversation-view">{active?<><div className="conversation-head"><div><h2>{active.customer_name||active.customer_phone}</h2><small>{active.customer_phone}</small></div><select value={active.status} onChange={e=>setStatus(e.target.value)}><option value="open">Open</option><option value="pending">Pending</option><option value="closed">Closed</option></select></div><div className="message-list">{messages.map(m=><div key={m.id} className={`message-bubble ${m.direction==='outbound'?'outgoing':''}`}><p>{m.text||`[${m.type} message]`}</p><small>{m.direction} · {new Date(m.received_at).toLocaleString()}</small></div>)}</div><form className="reply-form" onSubmit={send}><input value={text} onChange={e=>setText(e.target.value)} placeholder="Reply inside the 24-hour service window…" maxLength="4000"/><button className="btn-primary">Send</button></form><form className="template-form" onSubmit={sendTemplate}><input value={templateName} onChange={e=>setTemplateName(e.target.value)} placeholder="Approved template name"/><input value={templateLanguage} onChange={e=>setTemplateLanguage(e.target.value)} placeholder="Language code e.g. en"/><input value={templateParams} onChange={e=>setTemplateParams(e.target.value)} placeholder="Body variables separated by |"/><button className="btn-secondary">Send template</button></form></>:<div className="empty">Select a conversation to view messages.</div>}</section>
    </div>
  </>
}
