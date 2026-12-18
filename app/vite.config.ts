import { defineConfig } from 'vitest/config';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import { VitePWA } from 'vite-plugin-pwa';

// BASE_PATH vaut « /FreeLingo/ » sur GitHub Pages, « / » en local.
export default defineConfig({
  base: process.env.BASE_PATH ?? '/',
  plugins: [
    svelte(),
    VitePWA({
      // La nouvelle version attend un clic sur « Mettre à jour » : pas de rechargement en pleine séance.
      registerType: 'prompt',
      injectRegister: false,
      includeAssets: ['icons/apple-touch-icon.png', 'icons/icon.svg'],
      manifest: {
        name: 'FreeLingo : grammaire roumaine',
        short_name: 'FreeLingo',
        description: 'Apprendre la grammaire roumaine, en français, hors ligne.',
        lang: 'fr',
        start_url: '.',
        scope: '.',
        display: 'standalone',
        orientation: 'portrait',
        background_color: '#f5f7fb',
        theme_color: '#1f4e8c',
        icons: [
          { src: 'icons/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'icons/icon-512.png', sizes: '512x512', type: 'image/png' },
          { src: 'icons/icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        // Tout ce qu'il faut pour fonctionner sans réseau, contenu compris.
        globPatterns: ['**/*.{js,css,html,svg,png,json,webmanifest}'],
        // La page de relecture n'est pas utile hors ligne.
        globIgnores: ['relecture/**'],
        navigateFallbackDenylist: [/\/relecture\//],
        maximumFileSizeToCacheInBytes: 5 * 1024 * 1024,
        cleanupOutdatedCaches: true,
      },
    }),
  ],
  test: {
    include: ['tests/**/*.test.ts'],
  },
});
