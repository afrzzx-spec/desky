import React,{useRef,useEffect,useState} from 'react'
import {ChevronDown,FileText,MessageSquare,ArrowUp,Library,X,ArrowRight} from 'lucide-react'
import {date,type Context,type PDF,type Conversation} from '../services/api'
import ClickSpark from './ClickSpark'
import {GlassModal,GlassDropdown} from './Glass'

export function Dialog({title,close,children}:{title:string;close:()=>void;children:React.ReactNode}){
  const ref=useRef<HTMLDialogElement>(null)
  useEffect(()=>{ref.current?.showModal()},[])
  return <GlassModal ref={ref} onCancel={close} aria-label={title}>
    <div className="flex items-center justify-between"><h2>{title}</h2><button className="icon" aria-label="Close" onClick={close}><X/></button></div>
    {children}</GlassModal>
}

export function Composer({docs,selected,select,send,busy,initial='',go}:{docs:PDF[];selected:string[];select:(ids:string[])=>void;send:(q:string)=>void;busy?:boolean;initial?:string;go:Context['go']}){
  const [value,setValue]=useState(initial),[show,setShow]=useState(false)
  const submit=()=>{if(value.trim()&&!busy&&docs.length){send(value.trim());setValue('')}}
  return <div className="composer glass-panel">
      <textarea className="glass-input" aria-label="Ask a question" placeholder={docs.length?'Ask a question about your PDFs…':'Add a PDF to start asking questions'} disabled={busy||!docs.length}
      value={value} maxLength={768} onChange={e=>setValue(e.target.value)}
      onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();submit()}}}/>
    <div className="flex items-center justify-between">
      <button className="selector" disabled={busy} onClick={()=>docs.length?setShow(true):go('/library')}><Library size={16}/><span className="truncate">{!docs.length?'Add PDFs':!selected.length?'All documents':selected.length===1?docs.find(d=>d.id===selected[0])?.name||'Reselect PDF':selected.length+' PDFs'}</span><ChevronDown size={14}/></button>
      <ClickSpark><button className="primary send" aria-label="Send question" disabled={!value.trim()||busy||!docs.length} onClick={submit}><ArrowUp size={20}/></button></ClickSpark>
    </div>
    {show&&<Dialog title="Search documents" close={()=>setShow(false)}>
      <p>Clear the selection to search your full library.</p>
      <GlassDropdown className="choices">{docs.map(d=><label key={d.id}><input type="checkbox" checked={selected.includes(d.id)}
        onChange={e=>select(e.target.checked?[...selected,d.id]:selected.filter(i=>i!==d.id))}/>{d.name} · {d.id.slice(0,6)}</label>)}</GlassDropdown>
      <footer><button onClick={()=>select([])}>All documents</button><button className="primary" onClick={()=>setShow(false)}>Done</button></footer>
    </Dialog>}
  </div>
}

export function Row({item,go}:{item:PDF|Conversation;go:Context['go']}){
  const doc='name' in item
  return <button className="row w-full" onClick={()=>go(doc?'/chat?pdf='+item.id:'/chat/'+item.id)}>
    {doc?<FileText/>:<MessageSquare/>}<div className="min-w-0 flex-1"><strong className="truncate">{doc?item.name:item.title}</strong>
    <small>{doc?(item.pages??'—')+(item.pages===1?' page · ':' pages · ')+date(item.uploaded):date(item.updated)}</small></div><ArrowRight size={16}/></button>
}
