import { createContext, useContext, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import type { PaletteMode } from '@mui/material';
import { CssBaseline, ThemeProvider } from '@mui/material';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router-dom';
import { router } from './router';
import { AuthProvider } from './auth';
import { createAppTheme } from './theme';

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1 } },
});

type ColorModeContextValue = {
  mode: PaletteMode;
  toggleMode: () => void;
};

const ColorModeContext = createContext<ColorModeContextValue>({
  mode: 'light',
  toggleMode: () => {},
});

export function useColorMode() {
  return useContext(ColorModeContext);
}

function initialMode(): PaletteMode {
  const saved = localStorage.getItem('mentorspace-theme');
  if (saved === 'light' || saved === 'dark') return saved;

  return window.matchMedia('(prefers-color-scheme: dark)').matches
    ? 'dark'
    : 'light';
}

export function AppProviders(): ReactNode {
  const [mode, setMode] = useState<PaletteMode>(initialMode);

  const toggleMode = () => {
    setMode(current => {
      const next = current === 'light' ? 'dark' : 'light';
      localStorage.setItem('mentorspace-theme', next);
      return next;
    });
  };

  const theme = useMemo(() => createAppTheme(mode), [mode]);
  const colorMode = useMemo(
    () => ({ mode, toggleMode }),
    [mode]
  );

  return (
    <ColorModeContext.Provider value={colorMode}>
      <QueryClientProvider client={queryClient}>
        <ThemeProvider theme={theme}>
          <CssBaseline />
          <AuthProvider>
            <RouterProvider router={router} />
          </AuthProvider>
        </ThemeProvider>
      </QueryClientProvider>
    </ColorModeContext.Provider>
  );
}
