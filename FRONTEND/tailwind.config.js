/** @type {import('tailwindcss').Config} */

// =====================================================================
//  Style « Énergie » : encre + vert citron
//  Les anciennes couleurs (bleu, violet, émeraude…) utilisées dans les pages
//  sont redirigées vers ces deux palettes pour que tout le site reste cohérent.
// =====================================================================

// Encre : neutres froids, du fond clair au quasi-noir
const ink = {
  50: "#F4F5F7",
  100: "#EEF0F3",
  200: "#E4E6EB",
  300: "#D5D9E0",
  400: "#9AA1AD",
  500: "#5B6270",
  600: "#3A4250",
  700: "#262C35",
  800: "#1A1F27",
  900: "#0E1116",
  950: "#07090C",
};

// Citron : accent énergique (400 = couleur de marque #C6F432)
const lime = {
  50: "#F8FDE9",
  100: "#EFFBC8",
  200: "#E2F79B",
  300: "#D4F56A",
  400: "#C6F432",
  500: "#9CCB12",
  600: "#5E8A0B",
  700: "#47690A",
  800: "#38520D",
  900: "#2E4310",
  950: "#172504",
};

module.exports = {
  darkMode: ["class"],
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    container: {
      center: true,
      padding: "2rem",
      screens: {
        "2xl": "1400px",
      },
    },
    extend: {
      fontFamily: {
        sans: ["var(--font-inter)", "Inter", "system-ui", "sans-serif"],
        display: ["var(--font-display)", "Space Grotesk", "var(--font-inter)", "sans-serif"],
      },
      colors: {
        ink,
        lime,
        // Anciennes couleurs redirigées vers le style Énergie
        emerald: lime,
        green: lime,
        teal: lime,
        blue: ink,
        sky: ink,
        cyan: ink,
        indigo: ink,
        violet: ink,
        purple: ink,
        slate: ink,
        gray: ink,

        border: "hsl(var(--border))",
        input: "hsl(var(--input))",
        ring: "hsl(var(--ring))",
        background: "hsl(var(--background))",
        foreground: "hsl(var(--foreground))",
        primary: {
          DEFAULT: "hsl(var(--primary))",
          foreground: "hsl(var(--primary-foreground))",
        },
        secondary: {
          DEFAULT: "hsl(var(--secondary))",
          foreground: "hsl(var(--secondary-foreground))",
        },
        tertiary: {
          DEFAULT: "hsl(var(--tertiary))",
          foreground: "hsl(var(--tertiary-foreground))",
        },
        destructive: {
          DEFAULT: "hsl(var(--destructive))",
          foreground: "hsl(var(--destructive-foreground))",
        },
        muted: {
          DEFAULT: "hsl(var(--muted))",
          foreground: "hsl(var(--muted-foreground))",
        },
        accent: {
          DEFAULT: "hsl(var(--accent))",
          foreground: "hsl(var(--accent-foreground))",
        },
        popover: {
          DEFAULT: "hsl(var(--popover))",
          foreground: "hsl(var(--popover-foreground))",
        },
        card: {
          DEFAULT: "hsl(var(--card))",
          foreground: "hsl(var(--card-foreground))",
        },
        // Accents par fonctionnalité, harmonisés
        gym: {
          DEFAULT: "hsl(var(--gym) / <alpha-value>)",
          light: "hsl(var(--gym-light) / <alpha-value>)",
          dark: "hsl(var(--gym-dark) / <alpha-value>)",
        },
        nutrition: {
          DEFAULT: "hsl(var(--nutrition) / <alpha-value>)",
          light: "hsl(var(--nutrition-light) / <alpha-value>)",
          dark: "hsl(var(--nutrition-dark) / <alpha-value>)",
        },
        coach: {
          DEFAULT: "hsl(var(--gym) / <alpha-value>)",
          light: "hsl(var(--nutrition-light) / <alpha-value>)",
          dark: "hsl(var(--gym-dark) / <alpha-value>)",
        },
      },
      borderRadius: {
        lg: "var(--radius)",
        md: "calc(var(--radius) - 4px)",
        sm: "calc(var(--radius) - 8px)",
        xl: "calc(var(--radius) + 2px)",
        "2xl": "calc(var(--radius) + 6px)",
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};
