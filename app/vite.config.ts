import { defineConfig } from 'vitest/config';
import { svelte } from '@sveltejs/vite-plugin-svelte';

// BASE_PATH vaut « /FreeLingo/ » sur GitHub Pages, « / » en local.
export default defineConfig({
  base: process.env.BASE_PATH ?? '/',
  plugins: [svelte()],
  test: {
    include: ['tests/**/*.test.ts'],
  },
});
