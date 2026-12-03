/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        nocturne: {
          950: "#080712",
          900: "#100E20",
          850: "#17142C",
          800: "#231F3D",
        },
        aurora: {
          DEFAULT: "#0D9488",
          bright: "#14B8A6",
          glow: "#2DD4BF",
        },
        iris: {
          DEFAULT: "#5B46F6",
          soft: "#7C6AF6",
        },
        champagne: {
          DEFAULT: "#D97706",
          bright: "#FBBF24",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};
