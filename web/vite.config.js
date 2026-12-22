import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In development, API calls are forwarded to the Python server, so the browser sees one site.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://127.0.0.1:8010' } },
})
