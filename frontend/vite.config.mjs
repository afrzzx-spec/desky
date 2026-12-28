import {defineConfig, loadEnv} from 'vite'
import {existsSync} from 'node:fs'
import {resolve} from 'node:path'

export default defineConfig(async ({mode}) => {
  const port = Number(loadEnv(mode, process.cwd()).VITE_API_PORT || 8000)
  const has = name => existsSync(resolve('node_modules', name, 'package.json'))
  const full = ['@tailwindcss/vite','react-router-dom','lucide-react'].every(has)
  const plugins = []
  if(full) {
    const pluginName = '@tailwindcss/vite'
    plugins.push((await import(pluginName)).default())
  }
  else console.warn('Offline build: local history navigation, Lucide SVG and CSS. Run npm install for full dependencies.')
  return {
    plugins,
    resolve:{ alias:full?{'virtual-style.css':resolve('src/tailwind.css')}:{
      'react-router-dom':resolve('offline/router.tsx'),
      'lucide-react':resolve('offline/icons.tsx'),
      'virtual-style.css':resolve('offline/utilities.css')
    }},
    server:{host:'localhost',port:5173,strictPort:true,proxy:{'/api':'http://127.0.0.1:'+port}},
    define:{'__FULL_BUILD__': JSON.stringify(full)}
  }
})
