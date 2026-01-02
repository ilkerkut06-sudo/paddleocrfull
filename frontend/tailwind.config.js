/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./src/**/*.{js,jsx,ts,tsx}",
    "./public/index.html"
  ],
  theme: {
    extend: {
      colors: {
        'lpr-dark': '#0f172a',
        'lpr-darker': '#020617',
        'lpr-blue': '#3b82f6',
        'lpr-green': '#22c55e',
        'lpr-red': '#ef4444',
        'lpr-yellow': '#eab308',
        'lpr-gray': '#64748b',
      },
    },
  },
  plugins: [],
}
