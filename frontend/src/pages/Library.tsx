import React,{useRef,useState} from 'react'
import {Upload,Trash2,FileText,MessageSquare,Search} from 'lucide-react'
import {api,upload,size,date,pdfLink,type Context,type PDF} from '../services/api'
import {Dialog} from '../components/Common'
import {GlassCard,GlassInput} from '../components/Glass'

export default function Documents({data,go,refresh,notify,check}:Context){
  const [query,filter]=useState(''),[limit,more]=useState(30),[drag,setDrag]=useState(false)
  const [remove,confirm]=useState<PDF>(),[busy,setBusy]=useState(false)
  const [progress,setProgress]=useState(''),[result,report]=useState<string[]>([])
  const input=useRef<HTMLInputElement>(null)
  const docs=data.documents.filter(d=>d.name.toLowerCase().includes(query.toLowerCase()))
  async function add(files:File[]){
    if(!files.length||busy)return
    setBusy(true);report([])
    for(const [i,file] of files.entries()){
      const start=(i+1)+' / '+files.length+' · '+file.name+' · '
      setProgress(start+'Uploading')
      try{
        const added=await upload(file,n=>setProgress(start+(n===100?'Indexing…':n+'%')))
        report(prev=>[...prev,file.name+' · '+(added?'Indexed':'Already in library')])
      }catch(e){report(prev=>[...prev,file.name+' · '+String(e)])}
    }
    await refresh();check();setProgress('');setBusy(false)
  }
  async function erase(){
    if(!remove||busy)return
    setBusy(true)
    try{await api('documents/'+remove.id,'DELETE');await refresh();check();report([]);notify('PDF removed')}
    catch(e){notify(String(e))}
    finally{confirm(undefined);setBusy(false)}
  }
  return <>
    <div className="heading"><div><small>{data.stats.pdfs} document{data.stats.pdfs===1?'':'s'} · {size(data.stats.bytes)}</small><h1>PDF library</h1></div></div>
    <input hidden ref={input} type="file" multiple accept=".pdf,application/pdf" onChange={e=>{void add(Array.from(e.target.files||[]));e.target.value=''}}/>
    <button className={'drop w-full '+(drag?'drag':'')} disabled={busy} onClick={()=>input.current?.click()}
      onDragOver={e=>{e.preventDefault();setDrag(true)}} onDragLeave={()=>setDrag(false)}
      onDrop={e=>{e.preventDefault();setDrag(false);void add(Array.from(e.dataTransfer.files))}}>
      <Upload/><strong>{progress||'Drop PDFs here or browse files'}</strong><small>Text PDFs · 50 MB per file</small></button>
    <div role="status" className="results">{result.map((r,i)=><p key={i}>{r}</p>)}</div>
    <label className="search"><Search/><GlassInput placeholder="Search PDFs" value={query} onChange={e=>filter(e.target.value)}/></label>
    {!docs.length&&<p className="empty">{query?'No matching files.':'Your uploaded PDFs will appear here.'}</p>}
    <div className="library-grid">{docs.slice(0,limit).map(d=><GlassCard key={d.id} className="row document-card">
      <FileText/><div className="min-w-0 flex-1"><a href={pdfLink(d.id)} target="_blank" rel="noreferrer" className="truncate" title={d.name}>{d.name}</a>
      <small>{size(d.size)} · {d.pages??'—'} page{d.pages===1?'':'s'} · {date(d.uploaded)} · {d.id.slice(0,6)}</small>
      <small className="accent">{d.status} · {d.semantic?'Hybrid':'Keyword'}</small></div>
      <button className="icon" aria-label="Ask this PDF" onClick={()=>go('/chat?pdf='+d.id)}><MessageSquare/></button>
      <button className="icon" aria-label="Remove PDF" disabled={busy} onClick={()=>confirm(d)}><Trash2/></button></GlassCard>)}</div>
    {docs.length>limit&&<button onClick={()=>more(limit+30)}>Show more</button>}
    {remove&&<Dialog title="Delete PDF?" close={()=>confirm(undefined)}><p>{remove.name}</p>
      <p>This removes the local copy, search entries and saved excerpts. Your questions and answers stay in History.</p>
      <footer><button onClick={()=>confirm(undefined)}>Cancel</button><button className="danger" disabled={busy} onClick={erase}>Delete PDF</button></footer></Dialog>}
  </>
}
