/** @type {import("tailwindcss").Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        likely: "#16a34a",
        possible: "#d97706",
        low: "#dc2626",
        unknown: "#6b7280",
        navy: { DEFAULT: "#1a2a47", 800: "#223358", 700: "#2c3e64" },
        gold: "#f5a623",
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        display: ["Oswald", "Inter", "sans-serif"],
      },
    },
  },
  plugins: [],
};
