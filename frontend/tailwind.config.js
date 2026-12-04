/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        lab: {
          bg: '#0B1020',
          surface: '#111827',
          elevated: '#172033',
          border: '#293548',
          planner: '#60A5FA',
          executor: '#F59E0B',
          verifier: '#2DD4BF',
          replanner: '#A78BFA',
          store: '#34D399',
          orchestrator: '#38BDF8',
        },
      },
      fontFamily: {
        mono: ['JetBrains Mono', 'Cascadia Code', 'Consolas', 'monospace'],
        sans: ['Inter', 'Segoe UI', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
