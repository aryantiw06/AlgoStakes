/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // AlgoStakes "night ephemeris" system.
        // Neutrals are navy-tinted so every existing surface inherits the world.
        gray: {
          50: '#F5F8FB',
          100: '#E9EFF5',
          200: '#D3DDE6',
          300: '#B6C4D2',
          400: '#8FA1B5',
          500: '#6E8298',
          600: '#4C6077',
          700: '#2C3B4E',
          800: '#1E2B3A',
          900: '#0E1622',
          950: '#070B12',
        },
        blue: {
          50: '#EEF3FF', 100: '#DCE6FF', 200: '#B9CBFF', 300: '#9DB4FF',
          400: '#8BA4FF', 500: '#6E8CFF', 600: '#5474F2', 700: '#415DCC',
          800: '#2E4499', 900: '#1B2C66', 950: '#101B3D',
        },
        indigo: {
          50: '#F1EEFF', 100: '#E3DCFF', 200: '#C9B9FF', 300: '#B6A0FF',
          400: '#A08CFF', 500: '#8B72FF', 600: '#6C55E8', 700: '#5542C4',
          800: '#3A2E99', 900: '#2A1F66', 950: '#16103D',
        },
        purple: {
          50: '#F9F1FF', 100: '#F0E1FF', 200: '#DFC4FF', 300: '#CBA7FF',
          400: '#C79BFF', 500: '#A974FF', 600: '#8A52E8', 700: '#6B3FC4',
          800: '#4B2B99', 900: '#3A1F66', 950: '#1E103D',
        },
        emerald: {
          50: '#EAFBF5', 100: '#D0F5E8', 200: '#A5EAD2', 300: '#6FE0B8',
          400: '#2FD39B', 500: '#24B887', 600: '#199A70', 700: '#147957',
          800: '#0C4A38', 900: '#0A3B2D', 950: '#07291F',
        },
        green: {
          400: '#2FD39B', 500: '#24B887', 700: '#147957', 800: '#0C4A38',
          900: '#0A3B2D', 950: '#07291F',
        },
        red: {
          50: '#FFF0F1', 100: '#FFE0E2', 200: '#FFC2C6', 300: '#FF9CA2',
          400: '#FF6B72', 500: '#EF525C', 600: '#D83F4A', 700: '#B3313B',
          800: '#7A2430', 900: '#4A1620', 950: '#280B12',
        },
        amber: {
          50: '#FFF8EA', 100: '#FFEFD2', 200: '#FFDCA3', 300: '#F7C87F',
          400: '#F2B65A', 500: '#E5A23E', 600: '#C58229', 700: '#9C6020',
          800: '#6F4A1B', 900: '#4A3010', 950: '#2A1B08',
        },
        yellow: {
          400: '#F2B65A', 500: '#E5A23E', 800: '#6F4A1B', 900: '#4A3010', 950: '#2A1B08',
        },
        brand: {
          canvas: '#070B12',
          panel: '#0E1622',
          raised: '#131E2C',
          line: '#1E2B3A',
          lineStrong: '#2C3B4E',
          chalk: '#E9EFF5',
          muted: '#8FA1B5',
          accent: '#6E8CFF',
          positive: '#2FD39B',
          negative: '#FF6B72',
          annotation: '#F2B65A',
        },
      },
      fontFamily: {
        sans: ['"IBM Plex Sans"', 'ui-sans-serif', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
        mono: ['"IBM Plex Mono"', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'Consolas', 'monospace'],
      },
      boxShadow: {
        panel: '0 1px 2px rgba(0,0,0,.35), 0 12px 32px -18px rgba(0,0,0,.8)',
        lift: '0 8px 28px -12px rgba(0,0,0,.75)',
      },
      borderRadius: {
        panel: '14px',
      },
    },
  },
  plugins: [],
}
