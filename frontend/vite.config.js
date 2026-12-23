// =========================
// KONFIGURASI VITE (FRONTEND Rampio)
// Dev server port 5200; /api diteruskan ke backend lokal (port 8040)
// =========================
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

const vProxy = { '/api': { target: 'http://127.0.0.1:8040', changeOrigin: true } }

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { port: 5200, strictPort: true, proxy: vProxy },
  preview: { port: 5200, strictPort: true, proxy: vProxy },
})
