import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  const pilot = mode === 'pilot'
  const target = pilot ? 'http://127.0.0.1:8010' : env.VITE_API_ORIGIN || 'http://127.0.0.1:8000'
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(target)) {
    throw new Error('VITE_API_ORIGIN must be a loopback HTTP origin with a port')
  }
  const server = {
    host: '127.0.0.1',
    strictPort: true,
    proxy: { '/health': { target }, '/api/v1': { target } },
  }
  return {
    plugins: [react(), tailwindcss()],
    server: { ...server, port: 5173 },
    preview: { ...server, port: pilot ? 5176 : 4173 },
  }
})
