import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ mode }) => ({
  server: {
    strictPort: true,
    proxy: {
      '/api': loadEnv(mode, process.cwd(), 'API_TARGET').API_TARGET || 'http://127.0.0.1:8000',
    },
  },
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.js',
    globals: true,
  },
}))
