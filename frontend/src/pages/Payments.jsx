import { useEffect, useState } from 'react'
import api, { errorMessage } from '../lib/api'

export default function Payments() {
  const [rows,setRows]=useState([])
  const [error,setError]=useState('')
  const [notice,setNotice]=useState('')
  async function load(){try{const r=await api.get('/payments');setRows(r.data);setError('')}catch(e){setError(errorMessage(e))}}
  useEffect(()=>{load()},[])
  async function markCollected(row){try{await api.post(`/payments/${row.id}/mark-collected`);setNotice('Payment marked as collected.');await load()}catch(e){setError(errorMessage(e))}}
  async function markManualRefunded(row){if(!window.confirm('Confirm that the manual refund was physically paid back to the guest?'))return;try{await api.post(`/payments/${row.id}/mark-manual-refunded`);setNotice('Manual refund recorded.');await load()}catch(e){setError(errorMessage(e))}}
  async function refund(row){const raw=window.prompt(`Enter refund amount in INR (maximum ₹${Number(row.amount-row.refunded_amount).toFixed(2)}). Leave blank for full remaining refund.`);if(raw===null)return;const payload=raw.trim()?{amount:Number(raw)}:{};if(payload.amount!==undefined&&(!Number.isFinite(payload.amount)||payload.amount<=0)){setError('Enter a valid refund amount.');return}try{const r=await api.post(`/payments/${row.id}/refund`,payload);setNotice(`Refund request sent: ${r.data.refund_id||'provider accepted request'}. Final status waits for webhook.`);await load()}catch(e){setError(errorMessage(e))}}
  return <><div className="page-heading"><div><span className="eyebrow">FINANCIAL OPERATIONS</span><h1>Payments</h1><p>Review payments and initiate eligible Razorpay refunds.</p></div><button className="btn-secondary" onClick={load}>Refresh</button></div>
    {error&&<div className="alert">{error}</div>}{notice&&<div className="notice">{notice}</div>}
    <section className="panel"><div className="table-wrap"><table><thead><tr><th>Payment</th><th>Amount</th><th>Provider</th><th>Provider payment ID</th><th>Status</th><th>Refunded</th><th>Action</th></tr></thead><tbody>{rows.map(row=><tr key={row.id}><td><small>{row.id.slice(0,8)}</small></td><td>₹{Number(row.amount).toFixed(2)}</td><td>{row.provider||'—'}</td><td>{row.provider_payment_id||'—'}</td><td><span className="status">{row.status}</span></td><td>₹{Number(row.refunded_amount).toFixed(2)}</td><td>{row.provider==='manual'&&row.status==='pending'&&<button className="text-action" onClick={()=>markCollected(row)}>Mark collected</button>}{row.provider==='manual'&&row.status==='success'&&<button className="text-action" onClick={()=>markManualRefunded(row)}>Record refund</button>}{row.provider==='razorpay'&&row.status==='success'&&Number(row.refunded_amount)<Number(row.amount)&&<button className="text-action" onClick={()=>refund(row)}>Refund</button>}</td></tr>)}</tbody></table></div>{!rows.length&&<div className="empty">No payment records yet.</div>}</section>
  </>
}
