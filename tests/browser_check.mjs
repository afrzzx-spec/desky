// Optional Windows layout check. Uses an isolated Edge profile and local Streamlit.
import {spawn} from "node:child_process";
import {mkdtempSync, writeFileSync, rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {setTimeout as wait} from "node:timers/promises";

const tmp = mkdtempSync(join(tmpdir(), "study-desk-"));
const run = (exe,args) => spawn(exe,args,{windowsHide:true,stdio:["ignore","ignore","inherit"]});
const server = run(".venv/Scripts/python.exe",["-m","streamlit","run","app.py","--server.port=8579","--server.headless=true"]);
let chrome;
async function ready(url) {
  for(let i=0;i<60;i++){
    try {const response=await fetch(url); if(response.ok) return response;} catch {}
    await wait(500);
  }
  throw Error("Startup timeout for "+url);
}
try {
  await ready("http://127.0.0.1:8579/_stcore/health");
  chrome = run(process.env.DESK_BROWSER || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",[
    "--headless","--no-first-run","--disable-background-networking","--disable-gpu","--disable-crashpad-for-testing",
    "--user-data-dir="+tmp,"--remote-debugging-port=9399","http://127.0.0.1:8579"]);
  const tabs=await (await ready("http://127.0.0.1:9399/json/list")).json();
  const ws=new WebSocket(tabs.find(t=>t.type==="page" && t.url.includes("8579")).webSocketDebuggerUrl);
  await new Promise(resolve=>ws.onopen=resolve);
  let next=0;
  const calls=new Map();
  ws.onmessage=e=>{const x=JSON.parse(e.data);if(x.id)calls.get(x.id)(x.result)};
  const send=(method,params={})=>new Promise(resolve=>{
    const id=++next;calls.set(id,resolve);ws.send(JSON.stringify({method,id,params}));
  });
  const evaluate=async expression=>(await send("Runtime.evaluate",{expression,returnByValue:true})).result.value;
  for (const width of [1366,390]){
    await send("Emulation.setDeviceMetricsOverride",{width,height:850,deviceScaleFactor:1,mobile:width<600});
    await send("Page.reload");
    for(let i=0;i<60;i++){
      await wait(500);
      if(await evaluate("document.body.innerText.includes('Index PDFs') || document.body.innerText.includes('Search in')"))break;
    }
    await wait(800);
    const text=await evaluate("document.body.innerText");
    console.log(width,text.slice(0,500));
    const target=join(process.env.DESK_SHOTS || tmpdir(),"desk-"+width+".png");
    const shot=await send("Page.captureScreenshot");
    writeFileSync(target,Buffer.from(shot.data,"base64"));
    console.log(target);
    if(!text.includes("Library") || !text.includes("Settings") || text.includes("Could not complete"))throw Error("Missing UI");
    if(await evaluate("document.documentElement.scrollWidth > innerWidth"))throw Error("Horizontal overflow");
  }
  ws.close();
} finally {
  if(chrome)chrome.kill();
  server.kill();
  await wait(1000);
  rmSync(tmp,{recursive:true,force:true,maxRetries:4,retryDelay:300});
}
