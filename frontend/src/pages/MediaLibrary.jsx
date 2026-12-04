import { useEffect, useState } from 'react'
import { ImagePlus, Trash2, RefreshCw, ExternalLink } from 'lucide-react'
import api, { errorMessage } from '../lib/api'

const categories = [
  ['room','Room photos'],['exterior','Hotel exterior'],['views','Property views'],
  ['gallery','Gallery'],['menu','Restaurant / menu'],['amenity','Amenities'],
  ['event','Events'],['offer','Offers / banners'],['about','About the hotel']
]
export default function MediaLibrary() {
  const [items,setItems] = useState([])
  const [category,setCategory] = useState('room')
  const [files,setFiles] = useState([])
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  const [notice,setNotice] = useState('')
  async function load(){try{const r=await api.get('/media');setItems(r.data||[])}catch(e){setError(errorMessage(e))}}
  useEffect(()=>{load()},[])
  async function upload(e){
    e.preventDefault()
    if(!files.length)return
    setBusy(true);setError('');setNotice('')
    try{
      for(const file of files){
        const data=new FormData();data.append('file',file);data.append('category',category)
        await api.post('/media/upload',data,{headers:{'Content-Type':'multipart/form-data'}})
      }
      setFiles([]);setNotice(`${files.length} image(s) uploaded.`);await load()
    }catch(e){setError(errorMessage(e))}
    finally{setBusy(false)}
  }
  async function remove(item){
    if(!window.confirm(`Delete ${item.name}?`))return
    try{await api.delete(`/media/${encodeURIComponent(item.name)}`);setNotice('Image deleted.');await load()}catch(e){setError(errorMessage(e))}
  }
  return <div>
    <div className="page-heading"><div><span className="eyebrow">WEBSITE CONTENT</span><h1>Media Library</h1><p>Upload and manage hotel photos for rooms, property, dining and website sections.</p></div><button className="btn-secondary compact" onClick={load}><RefreshCw size={15}/> Refresh</button></div>
    {error&&<div className="alert">{error}</div>}{notice&&<div className="notice">{notice}</div>}
    <section className="panel" style={{padding:20,marginBottom:20}}>
      <form onSubmit={upload} style={{display:'grid',gap:14}}>
        <label>Image category<select value={category} onChange={e=>setCategory(e.target.value)}>{categories.map(([v,l])=><option key={v} value={v}>{l}</option>)}</select></label>
        <label>Choose images<input type="file" accept="image/jpeg,image/png,image/webp,image/avif" multiple onChange={e=>setFiles(Array.from(e.target.files||[]))}/></label>
        {files.length>0&&<p>{files.length} file(s) selected · Maximum 8 MB each</p>}
        <div><button className="btn-primary compact" disabled={busy||!files.length}><ImagePlus size={16}/>{busy?'Uploading…':'Upload images'}</button></div>
      </form>
    </section>
    <div className="page-heading"><div><h2>Uploaded images</h2><p>{items.length} image(s)</p></div></div>
    <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fill,minmax(210px,1fr))',gap:16}}>
      {items.map(item=><article className="panel" key={item.name} style={{overflow:'hidden'}}>
        <img src={item.url} alt={item.name} style={{width:'100%',height:155,objectFit:'cover',display:'block'}}/>
        <div style={{padding:12,display:'flex',alignItems:'center',justifyContent:'space-between',gap:8}}>
          <div style={{minWidth:0}}><b style={{display:'block',overflow:'hidden',textOverflow:'ellipsis'}}>{item.name}</b><small>{Math.round(item.size/1024)} KB</small></div>
          <div style={{display:'flex',gap:8}}><a href={item.url} target="_blank" rel="noreferrer" aria-label="Open image"><ExternalLink size={16}/></a><button className="text-action" onClick={()=>remove(item)} aria-label="Delete image"><Trash2 size={16}/></button></div>
        </div>
      </article>)}
      )}
    </div>
    {!items.length&&<div className="empty">No images uploaded yet.</div>}
    <p className="cell-sub" style={{marginTop:16}}>Upload stores the image in the hotel's media folder. Use the upload controls directly in Hotel Settings, Room Categories and Dining to attach images to the correct website content. Production deployment requires a persistent volume or external object storage.</p>
  </div>
}
