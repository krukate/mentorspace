import { createTheme, type ThemeOptions } from '@mui/material/styles';

const light = {
  bg: '#FAF8FF',
  surface: '#FFFFFF',
  elevated: '#F1EDFF',
  primary: '#7C3AED',
  hover: '#6D28D9',
  accent: '#DB2777',
  text: '#1E1B4B',
  muted: '#6B7280',
  border: '#D8D0F0',
  success: '#16A34A',
  warning: '#D97706',
  error: '#DC2626',
  onPrimary: '#FFFFFF',
};
const dark = {
  bg: '#120A16',
  surface: '#1B1021',
  elevated: '#26152E',
  primary: '#C084FC',
  hover: '#D8B4FE',
  accent: '#F472B6',
  text: '#FAF5FF',
  muted: '#B9A6C7',
  border: '#382447',
  success: '#34D399',
  warning: '#FBBF24',
  error: '#FB7185',
  onPrimary: '#2A0B3D',
};

export function createVioletTheme(options: ThemeOptions = {}) {
  const c = options.palette?.mode === 'dark' ? dark : light;
  const p = options.palette;
  return createTheme({
    ...options,
    palette: {
      ...p,
      primary: { main: c.primary, dark: c.hover, contrastText: c.onPrimary },
      secondary: { main: c.accent },
      background: { default: c.bg, paper: c.surface },
      text: { primary: c.text, secondary: c.muted },
      divider: c.border,
      success: { main: c.success },
      warning: { main: c.warning },
      error: { main: c.error },
      info: { main: c.primary },
      action: { ...p?.action, active: c.muted, hover: c.elevated, selected: c.elevated },
    },
  });
}
