import GlobalStyles from '@mui/material/GlobalStyles';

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

export function VioletFinish() {
  return <GlobalStyles styles={theme => {
    const c = theme.palette.mode === 'dark' ? dark : light;
    return {
      'html body, #root, #root main': { backgroundColor: c.bg, color: c.text },
      '#root .MuiAppBar-root, .MuiDrawer-root .MuiDrawer-paper': {
        background: c.surface, color: c.text, borderColor: c.border,
      },
      '.MuiDrawer-paperAnchorLeft > .MuiStack-root': { color: c.text },
      '.MuiDrawer-paperAnchorLeft .MuiTypography-root': { color: 'inherit' },
      '.MuiDrawer-paperAnchorLeft > .MuiStack-root > .MuiStack-root:first-child > .MuiBox-root:first-child': {
        background: c.primary, color: c.onPrimary, boxShadow: 'none',
      },
      '.MuiDrawer-paperAnchorLeft .MuiListItemButton-root': {
        color: c.muted, borderRadius: '6px',
      },
      '.MuiDrawer-paperAnchorLeft .MuiListItemButton-root:hover': {
        background: c.elevated, color: c.text,
      },
      '.MuiDrawer-paperAnchorLeft .MuiListItemButton-root.Mui-selected, .MuiDrawer-paperAnchorLeft .MuiListItemButton-root.Mui-selected:hover': {
        background: c.elevated, color: c.primary, boxShadow: 'inset 3px 0 ' + c.primary,
      },
      '#root .MuiCard-root, #root .MuiTableContainer-root, .MuiDialog-root .MuiDialog-paper': {
        background: c.surface, color: c.text, borderColor: c.border,
        borderRadius: '8px', boxShadow: 'none',
      },
      '#root .MuiTableCell-head': { background: c.elevated, color: c.text },
      '#root .MuiTableCell-root, .MuiDivider-root.MuiDivider-root': { borderColor: c.border },
      '.MuiButton-root.MuiButton-root': { borderRadius: '6px' },
      '.MuiButton-root.MuiButton-containedPrimary:not(.Mui-disabled)': {
        background: c.primary, color: c.onPrimary, boxShadow: 'none',
        '&:hover': { background: c.hover },
      },
      '.MuiButton-root.MuiButton-textPrimary:not(.Mui-disabled), .MuiButton-root.MuiButton-outlinedPrimary:not(.Mui-disabled)': {
        color: c.primary, '&:hover': { background: c.elevated, color: c.hover },
      },
      '.MuiOutlinedInput-root.MuiOutlinedInput-root': {
        background: c.surface, color: c.text, borderRadius: '6px',
        '& .MuiOutlinedInput-notchedOutline': { borderColor: c.border },
        '&.Mui-focused:not(.Mui-error) .MuiOutlinedInput-notchedOutline': { borderColor: c.primary },
        '&.Mui-error .MuiOutlinedInput-notchedOutline': { borderColor: c.error },
      },
      '.MuiTabs-root .MuiTab-root.Mui-selected': { color: c.primary },
      '.MuiTabs-root .MuiTabs-indicator, .MuiLinearProgress-root .MuiLinearProgress-barColorPrimary': {
        backgroundColor: c.primary,
      },
      '.MuiAppBar-root .MuiBadge-badge': {
        backgroundColor: c.accent, color: theme.palette.getContrastText(c.accent),
      },
    };
  }} />;
}
