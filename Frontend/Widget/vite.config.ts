import tailwindcss from '@tailwindcss/vite';
import adapter from '@sveltejs/adapter-node';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig, loadEnv } from 'vite';

export default defineConfig(({ command, mode }) => ({
	server:
		command === 'serve'
			? {
					proxy: {
						'/api/': {
							target: loadEnv(mode, import.meta.dirname, 'FASTAPI_BASE_URL').FASTAPI_BASE_URL,
							changeOrigin: true,
							rewrite: (path) => path.slice('/api'.length)
						}
					}
				}
			: undefined,
	plugins: [
		tailwindcss(),
		sveltekit({
			compilerOptions: {
				// Force runes mode for the project, except for libraries. Can be removed in svelte 6.
				runes: ({ filename }) =>
					filename.split(/[/\\]/).includes('node_modules') ? undefined : true
			},
			adapter: adapter()
		})
	]
}));
