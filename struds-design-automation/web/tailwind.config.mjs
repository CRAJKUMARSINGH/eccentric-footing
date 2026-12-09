export default {
  content: ["./src/**/*.{astro,html,js,jsx,md,mdx,svelte,ts,tsx,vue}"],
  theme: {
    extend: {
      colors: {
        ink: "#0d0f12",
        steel: "#0b4f9c",
        slate1: "#15181d",
        slate2: "#1e232b",
        edge: "#2c333d",
        dim: "#9aa4b2",
        paper: "#f4f5f7",
      },
      fontFamily: {
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
        sans: ["Inter", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};