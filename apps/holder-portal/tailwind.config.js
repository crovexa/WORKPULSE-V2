/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        glass: "rgba(255,255,255,0.06)",
      },
      boxShadow: {
        glow: "0 0 30px rgba(59,130,246,0.35)",
      },
    },
  },
  plugins: [],
};