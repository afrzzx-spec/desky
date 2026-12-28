import React from 'react'

type DivProps=React.HTMLAttributes<HTMLDivElement>
export function GlassPanel({className='',...props}:DivProps){return <section className={'glass-panel '+className} {...props}/>}
export function GlassCard({className='',...props}:DivProps){return <div className={'glass-card '+className} {...props}/>}
export function GlassButton({className='',...props}:React.ButtonHTMLAttributes<HTMLButtonElement>){return <button className={'glass-button '+className} {...props}/>}
export function GlassInput({className='',...props}:React.InputHTMLAttributes<HTMLInputElement>){return <input className={'glass-input '+className} {...props}/>}
export function GlassDropdown({className='',...props}:DivProps){return <div className={'glass-dropdown '+className} {...props}/>}
export const GlassModal=React.forwardRef<HTMLDialogElement,React.DialogHTMLAttributes<HTMLDialogElement>>(function GlassModal({className='',...props},ref){return <dialog ref={ref} className={'glass-modal '+className} {...props}/>})
