import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  darkMode: ['selector', '[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        canvas: 'var(--color-canvas)',
        surface: 'var(--color-surface)',
        subtle: 'var(--color-subtle)',
        border: 'var(--color-border)',
        ink: 'var(--color-ink)',
        muted: 'var(--color-muted)',
        accent: 'var(--color-accent)',
        'accent-ink': 'var(--color-accent-ink)',
        'approved-bg': 'var(--color-approved-bg)',
        'approved-ink': 'var(--color-approved-ink)',
        'pending-bg': 'var(--color-pending-bg)',
        'pending-ink': 'var(--color-pending-ink)',
        'rejected-bg': 'var(--color-rejected-bg)',
        'rejected-ink': 'var(--color-rejected-ink)',
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};

export default config;
