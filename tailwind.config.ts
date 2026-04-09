import type { Config } from 'tailwindcss'

const config: Config = {
  content: [
    './app/**/*.{ts,tsx}',
    './components/**/*.{ts,tsx}',
    './lib/**/*.{ts,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        navy: {
          DEFAULT: '#0A2240',
          50:  '#E8EFF7',
          100: '#C6D5E8',
          200: '#8AAAD0',
          300: '#4F7FB8',
          400: '#2A5490',
          500: '#0A2240',
          600: '#081B32',
          700: '#061426',
          800: '#040D19',
          900: '#02060D',
        },
        gold: {
          DEFAULT: '#C9A84C',
          50:  '#FAF4E4',
          100: '#F4E5BC',
          200: '#E8CB79',
          300: '#C9A84C',
          400: '#A8892A',
          500: '#7D6620',
          600: '#524316',
          700: '#27200B',
        },
        surface: {
          DEFAULT: '#0F2D4E',
          raised: '#162F52',
          card: '#1A3560',
          border: '#1E3D6B',
          muted: '#8896A6',
        },
      },
      fontFamily: {
        display: ['Bebas Neue', 'Impact', 'sans-serif'],
        mono:    ['JetBrains Mono', 'Fira Code', 'monospace'],
        body:    ['DM Sans', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        'card':  '0 1px 3px rgba(0,0,0,0.4), 0 4px 16px rgba(0,0,0,0.3)',
        'glow':  '0 0 20px rgba(201,168,76,0.25)',
        'inset': 'inset 0 1px 0 rgba(255,255,255,0.06)',
      },
      backgroundImage: {
        'grid-pattern': 'linear-gradient(rgba(255,255,255,0.03) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.03) 1px, transparent 1px)',
        'gold-gradient': 'linear-gradient(135deg, #C9A84C 0%, #E8CB79 50%, #C9A84C 100%)',
        'navy-gradient': 'linear-gradient(180deg, #0A2240 0%, #061426 100%)',
      },
      backgroundSize: {
        'grid': '32px 32px',
      },
      animation: {
        'fade-in':     'fadeIn 0.4s ease-out',
        'slide-up':    'slideUp 0.4s cubic-bezier(0.16,1,0.3,1)',
        'slide-right': 'slideRight 0.35s cubic-bezier(0.16,1,0.3,1)',
        'pulse-gold':  'pulseGold 2s ease-in-out infinite',
        'shimmer':     'shimmer 1.8s linear infinite',
      },
      keyframes: {
        fadeIn:    { from: { opacity: '0' }, to: { opacity: '1' } },
        slideUp:   { from: { opacity: '0', transform: 'translateY(16px)' }, to: { opacity: '1', transform: 'translateY(0)' } },
        slideRight:{ from: { opacity: '0', transform: 'translateX(-12px)' }, to: { opacity: '1', transform: 'translateX(0)' } },
        pulseGold: { '0%,100%': { opacity: '1' }, '50%': { opacity: '0.6' } },
        shimmer:   { from: { backgroundPosition: '-200% 0' }, to: { backgroundPosition: '200% 0' } },
      },
    },
  },
  plugins: [],
}

export default config
