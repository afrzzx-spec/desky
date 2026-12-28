import React from 'react'
import {Upload,ArrowRight,Library,FileText,MessageSquare,HardDrive,Check} from 'lucide-react'
import {type Context,size} from '../services/api'
import {Row} from '../components/Common'
import SpotlightCard from '../components/SpotlightCard'
import {GlassCard,GlassPanel} from '../components/Glass'

function Contours(){
  return <svg viewBox="0 0 620 200" preserveAspectRatio="none" className="contours" aria-hidden="true">
    <defs><linearGradient id="ink"><stop stopColor="#77dfaf" stopOpacity="0"/><stop offset=".55" stopColor="#7bdba1" stopOpacity=".7"/><stop offset="1" stopColor="#58b391" stopOpacity=".3"/></linearGradient></defs>
    {Array.from({length:44},(_,i)=><path key={i} d={'M0 '+(152+i*1.6)+' C150 '+(140-i*2.2)+' 180 '+(210+i)+' 290 '+(115+i*2)+' S420 '+(5+i*4.2)+' 490 '+(68+i*2.3)+' S570 '+(95+i*2)+' 640 '+(18+i*2.1)} stroke="url(#ink)" strokeWidth=".9" fill="none"/>)}
  </svg>
}
export default function Dashboard({data,go}:Context){
  const s=data.stats
  const metrics=[[Library,s.pdfs,'PDFs'],[FileText,s.pages,'Pages'],[MessageSquare,s.questions,'Questions'],[HardDrive,size(s.bytes),'PDF storage'],[Check,s.indexed,'Indexed']] as const
  return <>
    <div className="heading"><div><small>desky.</small><h1>Your workspace</h1></div><button className="secondary" onClick={()=>go('/library')}><Upload/>Upload PDFs</button></div>
    <SpotlightCard>
      <Contours/>
      <div className="hero"><span className="kicker"><BookMark/> Document chat</span>
      <h2>Ask your study materials</h2>
      <p>Get answers with page references from your own PDFs.</p>
      <button className="primary" onClick={()=>go(s.pdfs?'/chat':'/library')}>{s.pdfs?'Start a chat':'Add your first PDF'}<ArrowRight size={17}/></button></div>
    </SpotlightCard>
    <section className="metrics">{metrics.map(([Icon,value,title])=><GlassCard key={title} className="metric-card"><small><Icon size={15}/>{title}</small><b>{value}</b></GlassCard>)}</section>
    <div className="columns">{([['Recent documents',data.documents,'library'],['Recent chats',data.conversations,'history']] as const).map(([title,items,page])=>
      <GlassPanel key={page} className="dashboard-list"><div className="flex items-center justify-between"><h2>{title}</h2><button className="quiet" onClick={()=>go('/'+page)}>View all <ArrowRight size={14}/></button></div>
        {items.length?items.slice(0,5).map(item=><Row key={item.id} item={item} go={go}/>):<p className="empty">{page==='library'?'Your uploaded PDFs will appear here.':'Your first question starts a saved chat.'}</p>}</GlassPanel>)}</div>
  </>
}
function BookMark(){return <MessageSquare size={15}/>}
