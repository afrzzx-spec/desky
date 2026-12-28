import React,{useState} from 'react'
import {Search,Trash2,Pencil,Plus} from 'lucide-react'
import {Row,Dialog} from '../components/Common'
import {api,type Context,type Conversation} from '../services/api'
import {GlassInput,GlassCard} from '../components/Glass'

export default function Archive({data,refresh,go,notify}:Context){
  const [query,filter]=useState(''),[limit,more]=useState(40)
  const [edit,setEdit]=useState<Conversation>(),[title,rename]=useState(''),[deleting,remove]=useState(false),[busy,setBusy]=useState(false)
  const chats=data.conversations.filter(c=>c.title.toLowerCase().includes(query.toLowerCase()))
  function open(c:Conversation,del:boolean){setEdit(c);rename(c.title);remove(del)}
  async function save(){
    if(!edit||busy)return
    setBusy(true)
    try{await api('conversations/'+edit.id,deleting?'DELETE':'PATCH',deleting?undefined:{title});await refresh();setEdit(undefined);notify(deleting?'Chat deleted':'Chat renamed')}
    catch(e){notify(String(e))}finally{setBusy(false)}
  }
  return <>
    <div className="heading"><h1>Chat history</h1><button className="primary" onClick={()=>go('/chat')}><Plus/>New chat</button></div>
    <label className="search"><Search/><GlassInput placeholder="Search chat titles" value={query} onChange={e=>filter(e.target.value)}/></label>
    <div className="history-list">{chats.slice(0,limit).map(c=><GlassCard className="history-row" key={c.id}>
      <Row item={c} go={go}/>
      <button className="icon" aria-label="Rename chat" onClick={()=>open(c,false)}><Pencil/></button>
      <button className="icon" aria-label="Delete chat" onClick={()=>open(c,true)}><Trash2/></button>
    </GlassCard>)}</div>
    {!chats.length&&<p className="empty">{query?'No matching chats.':'Your saved conversations will appear here.'}</p>}
    {chats.length>limit&&<button onClick={()=>more(limit+40)}>Show more</button>}
    {edit&&<Dialog title={deleting?'Delete conversation?':'Rename conversation'} close={()=>setEdit(undefined)}>
      {deleting?<p>“{edit.title}” and its messages will be permanently removed.</p>:<input aria-label="Conversation title" value={title} maxLength={80} onChange={e=>rename(e.target.value)}/>}
      <footer><button onClick={()=>setEdit(undefined)}>Cancel</button><button className={deleting?'danger':'primary'} disabled={busy||!title.trim()} onClick={save}>{deleting?'Delete':'Save'}</button></footer>
    </Dialog>}
  </>
}
