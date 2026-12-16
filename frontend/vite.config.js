import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:8000', // Your FastAPI backend URL
        changeOrigin: true,
        // Uncomment the line below IF your FastAPI routes do NOT start with /api
        // rewrite: (path) => path.replace(/^\/api/, '')
      }
    }
  }
})