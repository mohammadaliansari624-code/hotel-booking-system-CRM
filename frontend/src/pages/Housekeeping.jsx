import { useEffect, useState } from 'react'
import { ClipboardCheck, Plus, RefreshCw } from 'lucide-react'
import api, { errorMessage } from '../lib/api'

export default function Housekeeping() {
  const [tasks, setTasks] = useState([])
  const [rooms, setRooms] = useState([])
  const [staff, setStaff] = useState([])
  const [form, setForm] = useState({ title: '', description: '', room_id: '', assigned_user_id: '', priority: 'normal', due_date: '' })
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  async function load() {
    try {
      const [taskResponse, roomResponse] = await Promise.all([api.get('/housekeeping/tasks'), api.get('/rooms')])
      setTasks(taskResponse.data)
      setRooms(roomResponse.data)
      setError('')
    } catch (err) { setError(errorMessage(err)) }
  }
  useEffect(() => { load() }, [])

  async function createTask(e) {
    e.preventDefault(); setBusy(true); setError(''); setNotice('')
    try {
      await api.post('/housekeeping/tasks', { ...form, room_id: form.room_id || null, assigned_user_id: form.assigned_user_id || null, due_date: form.due_date || null })
      setForm({ title: '', description: '', room_id: '', assigned_user_id: '', priority: 'normal', due_date: '' })
      setNotice('Housekeeping task created.')
      await load()
    } catch (err) { setError(errorMessage(err)) }
    finally { setBusy(false) }
  }

  async function updateTask(task, status) {
    try { await api.patch(`/housekeeping/tasks/${task.id}`, { status }); await load() }
    catch (err) { setError(errorMessage(err)) }
  }

  return <>
    <div className="page-heading"><div><span className="eyebrow">HOTEL OPERATIONS</span><h1>Housekeeping & tasks</h1><p>Create room cleaning and maintenance tasks and track their progress.</p></div><button className="btn-secondary compact" onClick={load}><RefreshCw size={15}/> Refresh</button></div>
    {error && <div className="alert">{error}</div>}{notice && <div className="notice">{notice}</div>}
    <form className="panel settings-form" onSubmit={createTask}>
      <h2><Plus size={18}/> Create task</h2>
      <div className="settings-grid">
        <label>Task title<input required minLength="2" value={form.title} onChange={e=>setForm(v=>({...v,title:e.target.value}))} placeholder="Clean room after checkout"/></label>
        <label>Room<select value={form.room_id} onChange={e=>setForm(v=>({...v,room_id:e.target.value}))}><option value="">General task / no room</option>{rooms.map(room=><option value={room.id} key={room.id}>Room {room.room_number}</option>)}</select></label>
        <label>Assign to staff<select value={form.assigned_user_id} onChange={e=>setForm(v=>({...v,assigned_user_id:e.target.value}))}><option value="">Unassigned</option>{staff.map(member=><option key={member.user_id} value={member.user_id}>{member.name} · {member.role}</option>)}</select></label>
        <label>Priority<select value={form.priority} onChange={e=>setForm(v=>({...v,priority:e.target.value}))}><option value="low">Low</option><option value="normal">Normal</option><option value="high">High</option><option value="urgent">Urgent</option></select></label>
        <label>Due date<input type="date" value={form.due_date} onChange={e=>setForm(v=>({...v,due_date:e.target.value}))}/></label>
        <label className="wide">Description<textarea rows="2" value={form.description} onChange={e=>setForm(v=>({...v,description:e.target.value}))}/></label>
      </div>
      <button className="btn-primary" disabled={busy}>{busy ? 'Creating…' : 'Create housekeeping task'}</button>
    </form>
    <section className="panel"><div className="panel-heading"><div><h2>Task board</h2><p>{tasks.length} tasks recorded</p></div></div>
      {tasks.length ? <div className="table-wrap"><table><thead><tr><th>Task</th><th>Room</th><th>Priority</th><th>Due</th><th>Status</th><th>Update</th></tr></thead><tbody>
        {tasks.map(task=><tr key={task.id}><td><b>{task.title}</b><small className="cell-sub">{task.description}</small></td><td>{task.room_number ? `Room ${task.room_number}` : '—'}</td><td><span className={`status ${task.priority==='urgent'?'maintenance':''}`}>{task.priority}</span></td><td>{task.due_date || '—'}</td><td><span className="status">{task.status.replace('_',' ')}</span></td><td><select value={task.status} onChange={e=>updateTask(task,e.target.value)}><option value="pending">Pending</option><option value="in_progress">In progress</option><option value="completed">Completed</option><option value="cancelled">Cancelled</option></select></td></tr>)}
      </tbody></table></div> : <div className="empty"><ClipboardCheck size={24}/><p>No housekeeping tasks yet.</p></div>}
    </section>
  </>
}
