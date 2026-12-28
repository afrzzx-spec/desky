import React,{useState,useEffect,useRef,lazy,Suspense} from 'react'
import {createRoot} from 'react-dom/client'
import {BrowserRouter,useNavigate,useLocation} from 'react-router-dom'
import {BookOpen,LayoutDashboard,MessageSquare,Library,History,Settings,Plus,Menu,ChevronRight,PanelLeft} from 'lucide-react'
import {api,type Overview,type Status} from './services/api'
import GhostFibers from './components/GhostFibers'
import 'virtual-style.css'
import './style.css'

const Dashboard=lazy(()=>import('./pages/Dashboard'))
const Chat=lazy(()=>import('./pages/Chat'))
const Documents=lazy(()=>import('./pages/Library'))
const Archive=lazy(()=>import('./pages/History'))
const Preferences=lazy(()=>import('./pages/Settings'))
const routes=[
  ['','Dashboard',LayoutDashboard,Dashboard],['chat','Chat',MessageSquare,Chat],
  ['library','Library',Library,Documents],['history','History',History,Archive],['settings','Settings',Settings,Preferences]
] as const

class Boundary extends React.Component<React.PropsWithChildren>{
  state={failed:false}
  static getDerivedStateFromError(){return {failed:true}}
  render(){return this.state.failed?<div className="empty">This view could not load. <button onClick={()=>location.reload()}>Reload</button></div>:this.props.children}
}
function App(){
  const {pathname}=useLocation(),navigate=useNavigate()
  const [section,id]=pathname.slice(1).split('/')
  const [,title,,View]=routes.find(r=>r[0]===section)||routes[0]
  const [data,setData]=useState<Overview|null>(null), [status,setStatus]=useState<Status|null>(null)
  const [open,setOpen]=useState(false),[compact,setCompact]=useState(false)
  const [error,setError]=useState(''),[notice,setNotice]=useState('')
  const pending=useRef(false)
  const [revision,restart]=useState(0)
  function go(path:string){setOpen(false);navigate(path)}
  function fresh(){restart(v=>v+1);go('/chat')}
  async function refresh(){
    try{setData(await api<Overview>('overview'));setError('')}
    catch(e){setError('Cannot reach desky. Check the local API and try again.')}
  }
  async function check(){
    if(pending.current)return
    pending.current=true
    try{setStatus(await api<Status>('ai/status'))}catch{setStatus(null)}finally{pending.current=false}
  }
  useEffect(()=>{void refresh();void check();const interval=setInterval(()=>{if(!document.hidden)void check()},45000)
    return()=>clearInterval(interval)},[])
  useEffect(()=>{if(notice){const t=setTimeout(()=>setNotice(''),4200);return()=>clearTimeout(t)}},[notice])
  useEffect(()=>{window.scrollTo(0,0);setOpen(false)},[pathname])
  const context={data:data!,go,refresh,status,check,notify:setNotice}
  return <><GhostFibers className="study-ghost-fibers" glowColor="#10b981" lineColor="#b6e66e" secondaryColor="#047857" gradient="depth" speed={0.5} scale={1} rotation={18} rollSpeed={0.15} layers={3} waves={1} twist={1.2} threads={72} volume={0.7} spread={1} density={1} thickness={1} flow={0.4} fiberStyle="dots" tips={0} foldGlow={1} perspective={0.65} depthOfField={0.85} focusDepth={0} particles={0.5} sparkle={0.5} glow={0.8} brightness={1} vignette={0.3} grain={0.06} mouseInteraction={true} hoverEffect="focus" mouseStrength={1} pulseOnClick={true} intro={true} lightMode={false}/><div className={'shell '+(open?'open ':'')+(compact?'compact':'')}>
    {open&&<button className="veil" aria-label="Close menu" onClick={()=>setOpen(false)}/>}
    <aside>
      <button className="brand" onClick={()=>go('/')}><BookOpen size={26}/>desky.</button>
      <button className="primary new" onClick={fresh}><Plus/>New chat</button>
      <nav>{routes.map(([path,name,Icon])=><button key={name} className={name===title?'active':''} onClick={()=>go('/'+path)}><Icon/>{name}</button>)}</nav>
      <div className="recents"><small>Recent chats</small>
        {data?.conversations.slice(0,6).map(c=><button key={c.id} className={id===c.id?'selected':''} onClick={()=>go('/chat/'+c.id)}><MessageSquare size={15}/><span className="truncate">{c.title}</span></button>)}
        {data&&!data.conversations.length&&<p>No conversations yet.</p>}
      </div>
      <button className="foot" onClick={()=>go('/settings')}><span className="machine"><PanelLeft/></span><span>Local workspace<small>On this computer</small></span><ChevronRight/></button>
    </aside>
    <main>
      <header className="flex items-center justify-between"><div className="flex items-center">
        <button className="icon" aria-label="Toggle menu" onClick={()=>matchMedia('(max-width:800px)').matches?setOpen(!open):setCompact(!compact)}><Menu/></button>
        <span className="crumb">Workspace</span><ChevronRight className="crumb" size={14}/>{title}</div>
        <button className="status" onClick={()=>go('/settings')}><i className={status&&!status.error?'online':''}/>{!status?'Checking AI':status.error?'Ollama offline':'Ollama online'}</button>
      </header>
      {error&&<div className="error">{error} <button onClick={refresh}>Retry</button></div>}
      <div className="page">
        <Boundary key={pathname}><Suspense fallback={<p>Opening {title}…</p>}>
          {data?<View key={pathname+revision} {...context} id={id}/>:!error&&<p>Opening your workspace…</p>}
        </Suspense></Boundary>
      </div>
    </main>
    {notice&&<div className="toast" role="status">{notice}</div>}
  </div></>
}
createRoot(document.getElementById('root')!).render(<BrowserRouter><App/></BrowserRouter>)
