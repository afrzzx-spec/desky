export type PDF = {id:string; name:string; pages:number|null; uploaded:string|null; size:number; semantic:boolean; status:string; chunks:number}
export type Conversation={id:string; title:string; updated:string}
export type Source={filename:string;page:number;document_id:string;text?:string}
export type Turn={question:string;answer:string;html:string;sources:Source[];mode:string}
export type Detail=Conversation & {selected:string[];turns:Turn[]}
export type Overview={documents:PDF[]; conversations:Conversation[]; stats:{pdfs:number;pages:number;bytes:number;questions:number;indexed:number}}
export type Status={error:string|null;cached:boolean;vectors:number|null;model:string}
export type Prefs={temperature:number;top_p:number;num_predict:number}
export type Context={data:Overview;status:Status|null;refresh:()=>Promise<void>;check:()=>void;go:(path:string)=>void;notify:(msg:string)=>void}
export async function api<T>(path:string,method='GET',payload?:unknown):Promise<T>{
  const response=await fetch('/api/'+path,{method,headers:payload?{'Content-Type':'application/json'}:{},body:JSON.stringify(payload)})
  if(!response.headers.get('content-type')?.includes('application/json')) throw Error('Local API unavailable. Check the server terminal.')
  const json=await response.json()
  if(!response.ok)throw Error(json.error||'Request failed')
  return json.data
}
export function upload(file:File,progress:(percent:number)=>void){
  return new Promise<boolean>((resolve,reject)=>{
    if(file.size>50*1024*1024||!file.name.toLowerCase().endsWith('.pdf'))return reject(Error('Choose a PDF under 50 MB.'))
    const request=new XMLHttpRequest()
    const form=new FormData()
    form.append('file',file)
    request.open('POST','/api/documents/upload')
    request.responseType='json'
    request.upload.onprogress=e=>{if(e.lengthComputable)progress(Math.floor(e.loaded*100/e.total))}
    request.onload=()=>request.response?.data?resolve(request.response.data.added):reject(Error(request.response?.error||'Upload failed'))
    request.onerror=()=>reject(Error('Connection lost during upload.'))
    request.send(form)
  })
}
export const size=(n:number)=>n>=1048576?(n/1048576).toFixed(1)+' MB':n>=1024?(n/1024).toFixed(1)+' KB':n+' B'
export const date=(s:string|null)=>s?new Date(s.includes('T')?s:s.replace(' ','T')+'Z').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'}):'Unavailable'
export const pdfLink=(id:string,page=1)=>'/api/documents/'+encodeURIComponent(id)+'/file#page='+page
