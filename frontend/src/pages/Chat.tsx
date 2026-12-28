import React,{useEffect,useRef,useState} from 'react'
import {Copy,BookOpen,ExternalLink,Plus,History} from 'lucide-react'
import {Composer} from '../components/Common'
import {api,pdfLink,type Context,type Detail,type Turn} from '../services/api'
import ClickSpark from '../components/ClickSpark'

export default function Chat({data,id,go,refresh,notify}:Context&{id?:string}){
  const [detail,setDetail]=useState<Detail>(),[error,setError]=useState(''),[waiting,setWaiting]=useState('')
  const [selected,select]=useState<string[]>(new URLSearchParams(location.search).getAll('pdf'))
  const end=useRef<HTMLDivElement>(null),mounted=useRef(true)
  const docs=data.documents.filter(d=>d.status==='Indexed')
  useEffect(()=>{
    mounted.current=true
    if(id)api<Detail>('conversations/'+id).then(d=>{if(mounted.current){setDetail(d);select(d.selected)}}).catch(e=>setError(e.message))
    return()=>{mounted.current=false}
  },[id])
  useEffect(()=>{if(waiting||detail?.turns.length)end.current?.scrollIntoView({block:'end'})},[waiting,detail])
  async function send(question:string){
    if(waiting)return
    setWaiting(question);setError('')
    try{
      const result=await api<{id:string;turn:Turn}>('chat','POST',{question,selected,conversation:id})
      await refresh()
      if(!mounted.current){notify('Answer saved in History');return}
      if(!id)go('/chat/'+result.id)
      else setDetail(d=>d&&{...d,turns:[...d.turns,result.turn]})
    }catch(e){setError(String(e)+' · '+question)}
    finally{setWaiting('')}
  }
  const missing=selected.some(key=>!docs.some(d=>d.id===key))
  const active=docs.filter(d=>!selected.length||selected.includes(d.id))
  const mode=active.every(d=>d.semantic)?'Hybrid':active.some(d=>d.semantic)?'Mixed':'Keyword'
  return <div className="chat">
    <div className="heading"><h2 className="truncate">{detail?.title||'New chat'}</h2>
      <div className="actions"><button className="icon" title="Conversation history" onClick={()=>go('/history')}><History/></button>
      {id&&<button className="secondary" onClick={()=>go('/chat')}><Plus/>New chat</button>}</div></div>
    <div className="thread">
      {!id&&!waiting&&<div className="intro"><BookOpen size={36}/><h1>{docs.length?'What are you studying?':'Start with a PDF'}</h1>
        <p>{docs.length?'Ask about a concept or find a specific detail. Each source links to its page.':'Open the library to add your study materials.'}</p></div>}
      {id&&!detail&&!error&&<p>Opening conversation…</p>}
      {detail?.turns.map((t,i)=><article key={i}>
        <div className="question">{t.question}</div>
        <div className="byline"><BookOpen size={17}/>desky. <small>{t.mode} search</small>
          <ClickSpark><button className="icon" aria-label="Copy answer" onClick={()=>navigator.clipboard.writeText(t.answer).then(()=>notify('Answer copied')).catch(()=>notify('Clipboard unavailable'))}><Copy size={15}/></button></ClickSpark></div>
        <div className="answer" dangerouslySetInnerHTML={{__html:t.html}}/>
        {t.sources.map((s,j)=><details key={j}><summary>{s.filename} · Page {s.page}</summary>
          {s.text?<><p className="excerpt">{s.text}</p><a href={pdfLink(s.document_id,s.page)} target="_blank" rel="noreferrer">Open page {s.page}<ExternalLink size={14}/></a></>:<p>PDF removed</p>}</details>)}
      </article>)}
      {waiting&&<><div className="question">{waiting}</div><p className="busy" role="status">Searching your documents and checking sources…</p></>}
      {error&&<div className="error">{error}</div>}
      <div ref={end}/>
    </div>
    <div className="dock">
      {missing&&<div className="error">A selected PDF is no longer available. <button onClick={()=>select([])}>Use all documents</button></div>}
      <Composer docs={docs} selected={selected} select={select} send={send} busy={!!waiting||!!id&&!detail||missing} go={go}/>
      <small>{docs.length?mode+' search · '+active.length+' PDF'+(active.length===1?'':'s')+' · Answers use your documents only':'No indexed documents'}</small>
    </div>
  </div>
}
