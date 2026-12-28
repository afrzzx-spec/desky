import React,{useEffect,useRef} from 'react'

type Spark={x:number;y:number;angle:number;distance:number;size:number;created:number}
type ClickSparkProps={children:React.ReactNode;sparkColor?:string;sparkCount?:number;sparkRadius?:number;sparkSize?:number;duration?:number;className?:string}

export default function ClickSpark({children,sparkColor='#8be0ae',sparkCount=5,sparkRadius=18,sparkSize=5,duration=360,className=''}:ClickSparkProps){
  const host=useRef<HTMLSpanElement>(null),canvas=useRef<HTMLCanvasElement>(null),sparks=useRef<Spark[]>([]),frame=useRef<number|undefined>(undefined),reduced=useRef(false)
  useEffect(()=>{
    const element=host.current,surface=canvas.current
    if(!element||!surface)return
    const context=surface.getContext('2d');if(!context)return
    const media=window.matchMedia('(prefers-reduced-motion: reduce)'),updateMotion=()=>{reduced.current=media.matches}
    updateMotion();media.addEventListener?.('change',updateMotion)
    const resize=()=>{const bounds=element.getBoundingClientRect(),ratio=window.devicePixelRatio||1;surface.width=Math.round(bounds.width*ratio);surface.height=Math.round(bounds.height*ratio);surface.style.width=bounds.width+'px';surface.style.height=bounds.height+'px';context.setTransform(ratio,0,0,ratio,0,0)}
    const observer=new ResizeObserver(resize);observer.observe(element);resize()
    const draw=(now:number)=>{const bounds=element.getBoundingClientRect();context.clearRect(0,0,bounds.width,bounds.height);sparks.current=sparks.current.filter(s=>now-s.created<duration);sparks.current.forEach(s=>{const progress=Math.min(1,(now-s.created)/duration),eased=1-Math.pow(1-progress,2),distance=s.distance*eased,x=s.x+Math.cos(s.angle)*distance,y=s.y+Math.sin(s.angle)*distance;context.save();context.globalAlpha=1-progress;context.strokeStyle=sparkColor;context.lineWidth=1.5;context.lineCap='round';context.beginPath();context.moveTo(x-Math.cos(s.angle)*s.size,y-Math.sin(s.angle)*s.size);context.lineTo(x+Math.cos(s.angle)*s.size,y+Math.sin(s.angle)*s.size);context.stroke();context.restore()});if(sparks.current.length)frame.current=requestAnimationFrame(draw);else frame.current=undefined}
    const click=(event:MouseEvent)=>{if(reduced.current)return;const bounds=element.getBoundingClientRect(),count=Math.max(1,Math.min(8,sparkCount));for(let index=0;index<count;index++)sparks.current.push({x:event.clientX-bounds.left,y:event.clientY-bounds.top,angle:Math.PI*2*index/count+(Math.random()-.5)*.25,distance:sparkRadius*(.8+Math.random()*.35),size:sparkSize*(.8+Math.random()*.35),created:performance.now()});if(!frame.current)frame.current=requestAnimationFrame(draw)}
    element.addEventListener('click',click)
    return()=>{element.removeEventListener('click',click);media.removeEventListener?.('change',updateMotion);observer.disconnect();if(frame.current)cancelAnimationFrame(frame.current)}
  },[duration,sparkColor,sparkCount,sparkRadius,sparkSize])
  return <span ref={host} className={'click-spark '+className}><canvas ref={canvas} aria-hidden="true"/>{children}</span>
}
