import { configDefaults, defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  worker: { format: 'es' },
  server: { host: '127.0.0.1', port: 1420, strictPort: true },
  clearScreen: false,
  test: {
    exclude: [...configDefaults.exclude, '**/artifacts/**'],
  },
});
