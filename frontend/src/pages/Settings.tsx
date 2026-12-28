import React,{useEffect,useState} from 'react'
import {RefreshCw} from 'lucide-react'
import {api,size,type Prefs,type Context} from '../services/api'
import {GlassPanel} from '../components/Glass'

export default function Preferences({data,status,refresh,check,notify}:Context){
  const [prefs,update]=useState<Prefs>(),[server,connect]=useState('Checking…'),[busy,setBusy]=useState(''),[error,setError]=useState('')
  function load(){
    api<{server:string}>('health').then(d=>connect(d.server+' · Connected')).catch(()=>connect('Offline'))
    api<Prefs>('settings').then(update).catch(e=>setError(e.message))
  }
  useEffect(load,[])
  const semantic=data.documents.filter(d=>d.semantic).length
  async function action(index:boolean){
    setBusy(index?'Setting up MiniLM and indexing…':'Saving…');setError('')
    try{
      if(index){await api('ai/semantic','POST');notify('Semantic search ready')}
      else{update(await api<Prefs>('settings','PATCH',prefs));notify('Settings saved')}
    }catch(e){setError(String(e))}
    finally{check();await refresh();setBusy('')}
  }
  return <>
    <div className="heading"><h1>Settings</h1><button className="secondary" onClick={()=>{load();check();void refresh()}}><RefreshCw/>Refresh</button></div>
    <GlassPanel className="panel settings-panel"><h2>Local services</h2>
      {Object.entries({'Backend':server,'Ollama':status?status.error||'Connected':'Checking…','Active model':status?.model||'—',
        'MiniLM L6 v2':!status?'Checking…':status.cached?'Cached · '+semantic+' PDFs indexed':'Not cached · Keyword search',
        'ChromaDB':!status?'Checking…':status.vectors==null?'Unavailable':status.vectors+' vectors',
        'PDF storage':size(data.stats.bytes)+' · '+data.stats.pdfs+' documents'}).map(([key,value])=><div className="setting" key={key}>{key}<span>{value}</span></div>)}
      {status&&(!status.cached||semantic<data.documents.length)&&<><p>Enable semantic search to download MiniLM if needed and index remaining PDFs on this computer.</p><button disabled={!!busy} className="secondary" onClick={()=>action(true)}>Enable semantic search</button></>}
    </GlassPanel>
    {prefs&&<GlassPanel className="panel settings-panel"><h2>Answer generation</h2><p>4,096 context tokens · One local request at a time</p>
      {(['temperature','top_p'] as const).map(key=><label className="setting" key={key}>{key==='top_p'?'Top-p':'Temperature'}
        <span><input type="range" min={key==='top_p'?0.1:0} max={key==='top_p'?1:0.8} step={0.05} value={prefs[key]} onChange={e=>update({...prefs,[key]:Number(e.target.value)})}/> {prefs[key].toFixed(2)}</span></label>)}
      <label className="setting">Answer token limit<select value={prefs.num_predict} onChange={e=>update({...prefs,num_predict:Number(e.target.value)})}>{[256,384,512].map(n=><option key={n}>{n}</option>)}</select></label>
      <button className="primary" disabled={!!busy} onClick={()=>action(false)}>Save settings</button>
    </GlassPanel>}
    {busy&&<p role="status">{busy}</p>}{error&&<p className="error">{error}</p>}
  </>
}
