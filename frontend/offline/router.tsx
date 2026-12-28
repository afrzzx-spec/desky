import React, {useSyncExternalStore} from 'react'
export function BrowserRouter({children}:React.PropsWithChildren){return <>{children}</>}
function subscribe(fn:()=>void){window.addEventListener('popstate',fn);return ()=>window.removeEventListener('popstate',fn)}
function go(url:string){history.pushState(null,'',url);window.dispatchEvent(new PopStateEvent('popstate'))}
export const useNavigate=()=>go
export function useLocation(){
  return new URL(useSyncExternalStore(subscribe,()=>location.href))
}
