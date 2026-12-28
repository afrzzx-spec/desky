// Adapted from the free React Bits Spotlight Card • https://reactbits.dev/components/spotlight-card
import React from 'react'
export default function SpotlightCard({children}:React.PropsWithChildren){
  return <section className="spotlight relative" onPointerMove={event=>{
    if(event.pointerType!=='mouse')return
    const surface=event.currentTarget
    const bounds=surface.getBoundingClientRect()
    surface.style.setProperty('--light', [event.clientX-bounds.x,event.clientY-bounds.y].map(n=>n+'px').join(' '))
  }}>{children}</section>
}
