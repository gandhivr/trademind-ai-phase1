import type { Config } from "tailwindcss";
const config: Config = {
  content: ["./app/**/*.{js,ts,jsx,tsx,mdx}", "./components/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: { extend: { colors: { ink: "#080D18", panel: "#101827", line: "#202C3D", muted: "#91A0B5", accent: "#6C8CFF" } } },
  plugins: [],
};
export default config;
