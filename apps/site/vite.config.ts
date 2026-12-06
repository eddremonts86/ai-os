import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

// The heading font arrives with the first paint instead of after the CSS: no swap to shift the layout.
// Only the Space Grotesk latin file (the mono is for the command and arrives later); a no-op in dev.
const preloadHeadingFont = (): Plugin => ({
  name: 'preload-heading-font',
  transformIndexHtml: {
    order: 'post',
    handler(_html, ctx) {
      const file = Object.keys(ctx.bundle ?? {}).find((name) => /space-grotesk-latin-wght-normal-.*\.woff2$/.test(name))
      if (!file) return
      return [{ tag: 'link', injectTo: 'head', attrs: { rel: 'preload', as: 'font', type: 'font/woff2', crossorigin: '', href: `/${file}` } }]
    },
  },
})

export default defineConfig({
  plugins: [react(), tailwindcss(), preloadHeadingFont()],
  resolve: { alias: { '@': path.resolve(import.meta.dirname, './src') } },
})
