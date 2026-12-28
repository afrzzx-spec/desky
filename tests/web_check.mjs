// End-to-end checks in an isolated temporary workspace. Run from the project root.
import {spawn} from 'node:child_process'
import {mkdtempSync,writeFileSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {setTimeout as wait} from 'node:timers/promises'
const base='http://127.0.0.1:'+(process.env.DESK_TEST_PORT||8591)
const debugPort=Number(process.env.DESK_DEBUG_PORT||9401)
const tmp=mkdtempSync(join(tmpdir(),'desk-check-'))
const profile=mkdtempSync(join(tmpdir(),'desk-browser-'))
const run=(cmd,args)=>spawn(cmd,args,{windowsHide:true,stdio:'ignore'})
const inspectHistory=process.env.DESK_READ_ONLY==='1'
const server=run('.venv/Scripts/python.exe',inspectHistory?
  ['-m','uvicorn','backend.main:app','--host','127.0.0.1','--port',String(process.env.DESK_TEST_PORT||8591)]:
  ['-m','tests.web_server',tmp])
let edge,ws
async function ready(url){
  for(let i=0;i<90;i++){
    if(server.exitCode!==null||edge?.exitCode!=null)throw Error('Test server or browser exited. Check ports.')
    try{const res=await fetch(url,{signal:AbortSignal.timeout(1500)});if(res.ok)return await res.json()}catch{}
    await wait(400)
  }
  throw Error('Startup failed: '+url)
}
try{
  await ready(base+'/api/health')
  if(server.exitCode!==null || (!inspectHistory && (await ready(base+'/api/documents')).data.length))throw Error('Isolation failed')
  edge=run('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',['--headless','--no-first-run','--disable-background-networking','--disable-gpu','--disable-crashpad-for-testing','--user-data-dir='+profile,'--remote-debugging-port='+debugPort,base])
  const tabs=await ready('http://127.0.0.1:'+debugPort+'/json/list')
  ws=new WebSocket(tabs.find(t=>t.url.startsWith(base+'/')).webSocketDebuggerUrl)
  await new Promise(resolve=>ws.onopen=resolve)
  const calls=new Map()
  let n=0
  ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id){calls.get(m.id)(m.result);calls.delete(m.id)}
    if(m.method==='Runtime.exceptionThrown')console.log(m.params.exceptionDetails.exception?.description)
    if(m.method==='Log.entryAdded')console.log(m.params.entry.text.slice(0,300))
  }
  const send=(method,params={})=>new Promise((resolve,reject)=>{
    const id=++n
    const timer=setTimeout(()=>reject(Error('Browser timed out: '+method)),12000)
    calls.set(id,value=>{clearTimeout(timer);resolve(value)})
    ws.send(JSON.stringify({method,id,params}))
  })
  const js=async expression=>(await send('Runtime.evaluate',{expression,returnByValue:true})).result.value
  async function until(expr,max=100){
    for(let i=0;i<max;i++){if(await js(expr))return;await wait(200)}
    throw Error(expr+' missing: '+(inspectHistory?'private workspace':await js('document.body.innerText.slice(-700)')))
  }
  const visible=text=>until('document.body.innerText.includes('+JSON.stringify(text)+')')
  async function click(selector){
    await until('document.querySelector('+JSON.stringify(selector)+')!==null')
    await js('document.querySelector('+JSON.stringify(selector)+').click()')
  }
  async function set(selector,value){
    await js('(()=>{const input=document.querySelector('+JSON.stringify(selector)+'); Object.getOwnPropertyDescriptor(Object.getPrototypeOf(input),"value").set.call(input,'+JSON.stringify(value)+');input.dispatchEvent(new Event("input",{bubbles:true}))})()')
  }
  async function width(w){
    await send('Emulation.setDeviceMetricsOverride',{width:w,height:858,mobile:w<600,deviceScaleFactor:1})
    await wait(350)
    if(await js('document.documentElement.scrollWidth>innerWidth'))throw Error('Overflow '+w)
  }
  async function shot(name){
    if(process.env.DESK_SHOTS)writeFileSync(join(process.env.DESK_SHOTS,name+'.png'),Buffer.from((await send('Page.captureScreenshot')).data,'base64'))
  }
  await send('Log.enable')
  await send('Runtime.enable')
  await send('Page.reload')
  await visible('Your workspace')
  await width(1366)
  if(inspectHistory){
    let verified=0
    for(const chat of (await ready(base+'/api/conversations')).data){
      const detail=(await ready(base+'/api/conversations/'+chat.id)).data
      const expected=detail.turns.flatMap(t=>t.sources.filter(s=>s.text).map(s=>base+'/api/documents/'+s.document_id+'/file#page='+s.page))
      if(!expected.length)continue
      await send('Page.navigate',{url:base+'/chat/'+chat.id})
      await until('document.querySelectorAll("details a").length==='+expected.length)
      const links=await js('Array.from(document.querySelectorAll("details a"),a=>a.href)')
      if(JSON.stringify(links)!==JSON.stringify(expected))throw Error('Citation mismatch')
      for(const link of links){
        const pdf=await fetch(link,{headers:{Range:'bytes=0-4'}})
        if(!pdf.ok||!(await pdf.text()).startsWith('%PDF-'))throw Error('PDF read failed')
        verified++
      }
    }
    if(!verified)throw Error('No stored citations to verify')
    console.log('Verified saved page links and PDF responses:',verified)
  }else{
  await click('nav button:nth-child(3)')
  await visible('PDF library')
  const root=(await send('DOM.getDocument')).root
  const file=await send('DOM.querySelector',{nodeId:root.nodeId,selector:'input[type=file]'})
  await send('DOM.setFileInputFiles',{nodeId:file.nodeId,files:[join(tmp,'Hours.pdf')]})
  await until('document.body.innerText.includes("2 pages")',300)
  await width(390);await shot('web-library');await width(1366)
  console.log('Library upload and metadata passed')
  await click('button[aria-label="Ask this PDF"]')
  await visible('Answers use your documents only')
  const live=process.env.RUN_LIVE==='1'
  await set('textarea',live?'What time does the library open?':'galactic planets')
  await click('.send:not(:disabled)')
  await until('document.querySelector(".answer")!==null',1100)
  if(live){
    await click('summary')
    await until('document.querySelector("details a")?.href.endsWith("#page=2")')
    if(!/nine|9/i.test(await js('document.querySelector(".answer").innerText')))throw Error('Wrong answer')
  }else await visible('enough information')
  await shot('web-chat')
  await width(390);await width(1366)
  console.log('Chat passed, live =',live)
  await click('nav button:nth-child(4)')
  await click('[aria-label="Rename chat"]')
  await set('dialog input','Opening hours')
  await click('dialog .primary')
  await visible('Opening hours')
  await click('nav button:nth-child(5)')
  await visible('Answer generation')
  await click('.panel .primary')
  await visible('Settings saved')
  await click('.brand')
  await visible('Recent documents')
  await until('document.querySelectorAll(".metrics b")[2].textContent==="1"')
  await wait(4300)
  await shot('web-desktop')
  await width(800);await width(390);await shot('web-mobile')
  await click('header .icon')
  await click('nav button:nth-child(4)')
  await click('[aria-label="Delete chat"]')
  await click('dialog .danger')
  await visible('Your saved conversations')
  await click('header .icon')
  await click('nav button:nth-child(3)')
  await click('[aria-label="Remove PDF"]')
  await click('dialog .danger')
  await visible('Your uploaded PDFs')
  console.log('History, settings, aggregate statistics, mobile menu, confirmed deletions passed')
  }
}finally{
  ws?.close()
  edge?.kill()
  server.kill()
  await wait(1000)
  for(const p of [profile,tmp])rmSync(p,{recursive:true,force:true,maxRetries:4,retryDelay:350})
}
