/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        likely: "#16a34a",
        possible: "#d97706",
        low: "#dc2626",
        unknown: "#6b7280",
      },
    },
  },
  plugins: [],
};
