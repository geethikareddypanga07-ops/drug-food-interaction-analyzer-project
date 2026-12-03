/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#f8f7f4',
        rail: '#111827',
        surface: {
          DEFAULT: '#f8f7f4',
          50: '#ffffff',
          100: '#f5f4f0',
          200: '#ebe9e2',
          300: '#dcd9d0',
          400: '#c7c3b8',
          border: '#e5e3dc',
          'border-hover': '#d1cec4',
        },
        brand: {
          DEFAULT: '#0f766e',
          hover: '#115e59',
          soft: '#f0fdfa',
          border: '#99f6e4',
        },
      },
      fontFamily: {
        display: ['"Plus Jakarta Sans"', 'Inter', '-apple-system', 'BlinkMacSystemFont', 'sans-serif'],
        sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', 'sans-serif'],
        mono: ['"IBM Plex Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      animation: {
        'fade-in': 'fadeIn 0.2s ease-out forwards',
        'slide-left': 'slideLeft 0.22s ease-out forwards',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        slideLeft: {
          '0%': { opacity: '0', transform: 'translateX(14px)' },
          '100%': { opacity: '1', transform: 'translateX(0)' },
        },
      },
      boxShadow: {
        panel: '0 1px 2px rgba(17, 24, 39, 0.05)',
        elevated: '0 8px 24px -6px rgba(17, 24, 39, 0.12), 0 2px 6px -2px rgba(17, 24, 39, 0.05)',
      },
    },
  },
  plugins: [],
};
