import { createVioletTheme as createTheme } from './violetTheme';
import { alpha } from '@mui/material/styles';
import type { PaletteMode } from '@mui/material';

const light = {
  canvas: '#F5F2EC', paper: '#FFFCF7', soft: '#EFEBE3', ink: '#2b2620', muted: '#7a8768',
  line: '#DED9D0', primary: '#c0633b', primaryDark: '#a15331', primarySoft: '#eff2eb', mint: '#2D8A79',
};
const night = {
  canvas: '#151210', paper: '#241f1a', soft: '#312b25', ink: '#F4F1EA', muted: '#b8bfad',
  line: '#443b32', primary: '#e7c1b1', primaryDark: '#dfe5d7', primarySoft: '#48503d', mint: '#5CC9B2',
};

export const createAppTheme = (mode: PaletteMode) => {
  const dark = mode === 'dark';
  const color = dark ? night : light;
  return createTheme({
    palette: {
      mode,
      primary: { main: color.primary, dark: color.primaryDark, light: color.primarySoft, contrastText: dark ? '#211d19' : '#FFFFFF' },
      secondary: { main: color.mint },
      success: { main: dark ? '#62C4A4' : '#27826B' }, warning: { main: dark ? '#EDB86A' : '#B77A27' },
      error: { main: dark ? '#F17F8C' : '#BC4B5A' }, info: { main: dark ? '#dba38b' : '#9c5030' },
      background: { default: color.canvas, paper: color.paper }, text: { primary: color.ink, secondary: color.muted }, divider: color.line,
      action: { hover: alpha(color.primary, dark ? .11 : .07), selected: color.primarySoft, focus: alpha(color.primary, .18) },
    },
    typography: {
      fontFamily: '"Instrument Sans", "Segoe UI Variable", "Segoe UI", sans-serif',
      h1: { fontFamily: '"Bricolage Grotesque", "Segoe UI Variable", sans-serif' },
      h2: { fontFamily: '"Bricolage Grotesque", "Segoe UI Variable", sans-serif' },
      h3: { fontFamily: '"Bricolage Grotesque", "Segoe UI Variable", sans-serif' },
      h4: { fontFamily: '"Bricolage Grotesque", "Segoe UI Variable", sans-serif', fontSize: '2.05rem', fontWeight: 720, letterSpacing: '-.045em', lineHeight: 1.15 },
      h5: { fontFamily: '"Bricolage Grotesque", "Segoe UI Variable", sans-serif', fontSize: '1.42rem', fontWeight: 700, letterSpacing: '-.03em' },
      h6: { fontFamily: '"Bricolage Grotesque", "Segoe UI Variable", sans-serif', fontSize: '1.08rem', fontWeight: 690, letterSpacing: '-.018em' },
      body1: { fontSize: '.96rem', lineHeight: 1.62 }, body2: { fontSize: '.875rem', lineHeight: 1.55 },
      button: { fontWeight: 650, textTransform: 'none', letterSpacing: 0 }, overline: { fontWeight: 750, letterSpacing: '.12em' },
    },
    shape: { borderRadius: 14 },
    components: {
      MuiCssBaseline: { styleOverrides: {
        body: { WebkitFontSmoothing: 'antialiased', backgroundColor: color.canvas,
          backgroundImage: dark ? 'radial-gradient(circle at 82% 0%, rgba(201,115,79,.08), transparent 32%)' : 'radial-gradient(circle at 82% 0%, rgba(220,164,140,.13), transparent 31%)',
          backgroundAttachment: 'fixed' },
        '::selection': { backgroundColor: dark ? '#656f56' : '#e8ece2' }, a: { color: 'inherit' },
        '*': { scrollbarColor: `${dark ? '#59634c' : '#C6C0B7'} transparent`, scrollbarWidth: 'thin' },
      } },
      MuiPaper: { styleOverrides: { root: { backgroundImage: 'none' } } },
      MuiCard: { defaultProps: { variant: 'outlined' }, styleOverrides: { root: { borderColor: color.line, borderRadius: 18,
        backgroundColor: color.paper, boxShadow: dark ? '0 12px 36px rgba(0,0,0,.16)' : '0 12px 34px rgba(67,58,45,.055)',
        transition: 'border-color .18s ease, box-shadow .18s ease, transform .18s ease' } } },
      MuiCardContent: { styleOverrides: { root: { padding: 24, '&:last-child': { paddingBottom: 24 } } } },
      MuiButton: { defaultProps: { disableElevation: true }, styleOverrides: {
        root: { borderRadius: 11, minHeight: 41, paddingInline: 18 },
        contained: { boxShadow: `0 7px 18px ${alpha(color.primary, .19)}`, '&:hover': { boxShadow: `0 9px 24px ${alpha(color.primary, .27)}` } },
        outlined: { borderColor: dark ? '#545d48' : '#D2CCC2', backgroundColor: alpha(color.paper, .62) },
      } },
      MuiTextField: { defaultProps: { size: 'small', variant: 'outlined' } },
      MuiOutlinedInput: { styleOverrides: { root: { borderRadius: 12, minHeight: 44, backgroundColor: dark ? color.soft : '#FFFEFB',
        '& fieldset': { borderColor: color.line }, '&:hover fieldset': { borderColor: alpha(color.primary, .65) },
        '&.Mui-focused': { boxShadow: `0 0 0 3px ${alpha(color.primary, .13)}` } } } },
      MuiInputLabel: { styleOverrides: { root: { fontSize: '.9rem' } } },
      MuiDrawer: { styleOverrides: { paper: { backgroundImage: 'none' } } }, MuiAppBar: { styleOverrides: { root: { backgroundImage: 'none' } } },
      MuiTableContainer: { styleOverrides: { root: { borderRadius: 16, border: `1px solid ${color.line}` } } },
      MuiTableHead: { styleOverrides: { root: { backgroundColor: dark ? '#302a24' : '#F0ECE5' } } },
      MuiTableCell: { styleOverrides: { head: { color: color.muted, fontSize: '.73rem', fontWeight: 760, textTransform: 'uppercase', letterSpacing: '.055em', borderBottomColor: color.line },
        root: { borderBottomColor: dark ? '#3b342c' : '#E9E4DC', padding: '15px 18px' } } },
      MuiTableRow: { styleOverrides: { root: { '&:last-child td': { borderBottom: 0 }, '&:hover': { backgroundColor: alpha(color.primary, .035) } } } },
      MuiChip: { styleOverrides: { root: { fontWeight: 650, borderRadius: 9, borderColor: alpha(color.muted, .28) } } },
      MuiDialog: { styleOverrides: { paper: { borderRadius: 22, border: `1px solid ${color.line}`, boxShadow: dark ? '0 28px 80px rgba(0,0,0,.44)' : '0 28px 80px rgba(70,58,43,.16)' } } },
      MuiDialogTitle: { styleOverrides: { root: { fontFamily: '"Bricolage Grotesque", "Segoe UI Variable", sans-serif', fontWeight: 700, padding: '24px 26px 14px' } } },
      MuiDialogContent: { styleOverrides: { root: { paddingInline: 26 } } }, MuiDialogActions: { styleOverrides: { root: { padding: '18px 26px 24px' } } },
      MuiAlert: { styleOverrides: { root: { borderRadius: 12, alignItems: 'center' } } },
      MuiLinearProgress: { styleOverrides: { root: { height: 8, borderRadius: 9, backgroundColor: alpha(color.primary, .11) }, bar: { borderRadius: 9 } } },
      MuiTabs: { styleOverrides: { root: { minHeight: 46 }, indicator: { borderRadius: 5, height: 3 } } },
      MuiTab: { styleOverrides: { root: { textTransform: 'none', fontWeight: 650, minHeight: 46, paddingInline: 18 } } },
      MuiMenu: { styleOverrides: { paper: { border: `1px solid ${color.line}`, borderRadius: 14, boxShadow: dark ? '0 18px 45px rgba(0,0,0,.35)' : '0 18px 45px rgba(58,49,38,.12)' } } },
      MuiTooltip: { styleOverrides: { tooltip: { borderRadius: 8, fontSize: '.76rem' } } }, MuiSkeleton: { styleOverrides: { root: { borderRadius: 10 } } },
    },
  });
};

export const theme = createAppTheme('light');
