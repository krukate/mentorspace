import { PasswordField } from '../components/PasswordField';
import { useState } from 'react';
import { Navigate } from 'react-router-dom';
import { Alert, Button, CircularProgress, Container, Stack, Typography } from '@mui/material';
import { changePassword } from '../api/auth';
import { ApiError } from '../api/client';
import { useAuth } from '../app/auth';

export function InitialPasswordPage() {
  const { user, loading, refresh, logout } = useAuth();
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  if (loading) return <CircularProgress />;
  if (!user) return <Navigate to="/login" replace />;
  if (!user.must_change_password) return <Navigate to="/dashboard" replace />;
  return <Container maxWidth="xs" sx={{ py: 5 }}>
    <Stack component="form" spacing={2} onSubmit={async event => {
      event.preventDefault();
      setBusy(true);
      setError('');
      try {
        await changePassword(undefined, password);
        await refresh();
      } catch (reason) {
        const details = reason instanceof ApiError ? reason.details : null;
        const fields = details && typeof details === 'object' ? Object.values(details) : [];
        setError(fields.flat().filter((value): value is string => typeof value === 'string').join(' ') || 'Не удалось сменить пароль.');
      } finally {
        setBusy(false);
      }
    }}>
      <Typography variant="h4" component="h1">Смена временного пароля</Typography>
      {error && <Alert severity="error">{error}</Alert>}
      <PasswordField id="initial-password" label="Новый пароль" autoComplete="new-password" value={password} onChange={setPassword}/>
      <Button type="submit" variant="contained" disabled={busy}>Сменить пароль</Button>
      <Button disabled={busy} onClick={() => { void logout().catch(() => setError('Не удалось выйти.')); }}>Выйти</Button>
    </Stack>
  </Container>;
}
