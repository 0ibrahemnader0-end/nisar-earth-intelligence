/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        nisar: {
          primary: {
            DEFAULT: '#1a365d',
            dark: '#0f2240',
            light: '#2a4a7f',
            50: '#f0f5fa',
            100: '#e1ecf5',
            800: '#1a365d',
            900: '#0f2240',
          },
          teal: {
            DEFAULT: '#0d9488',
            dark: '#0f766e',
            light: '#14b8a6',
            50: '#f0fdfa',
            100: '#ccfbf1',
            500: '#14b8a6',
            600: '#0d9488',
            700: '#0f766e',
          },
        },
      },
      fontFamily: {
        sans: [
          'system-ui',
          '-apple-system',
          'BlinkMacSystemFont',
          '"Segoe UI"',
          'Roboto',
          '"Noto Sans Arabic"',
          'Tahoma',
          'Arial',
          'sans-serif',
        ],
      },
    },
  },
  plugins: [],
};
