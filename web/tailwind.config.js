export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#FFFFFF",
        soft: "#F8F9FA",
        ink: "#111111",
        slate: "#555555",
        muted: "#888888",
        coral: "#FF5A26",
        amber: "#FF8A3D",
        pink: "#FF5E7E",
        charcoal: "#141210",
        line: "#EAEAEA",
      },
      fontFamily: {
        sans: ["Tillana", "Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        serif: ["Tillana", "Iowan Old Style", "Palatino Linotype", "Georgia", "serif"],
        mono: ["Tillana", "ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"],
      },
      boxShadow: {
        soft: "0 30px 80px -40px rgba(20,18,16,0.35)",
        card: "0 20px 50px -30px rgba(20,18,16,0.25)",
      },
      borderRadius: {
        "4xl": "32px",
      },
    },
  },
  plugins: [],
};
