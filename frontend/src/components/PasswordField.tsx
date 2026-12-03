import { useState } from 'react';
import { IconButton, InputAdornment, SvgIcon, TextField } from '@mui/material';

type Props = { id: string; label?: string; autoComplete: 'new-password' | 'current-password'; value: string; onChange: (value: string) => void };

export function PasswordField({ id, label, autoComplete, value, onChange }: Props) {
  const [showPassword, setShowPassword] = useState(false);
  return (
       <TextField id={id} label={label} fullWidth sx={{'& input::-ms-reveal':{display:'none'}}} autoComplete={autoComplete} type={showPassword ? 'text' : 'password'}
         value={value} onChange={e=>onChange(e.target.value)} required
         slotProps={{input: {
           sx: { pr: 0, '& input': { pr: '52px', borderRadius: 'inherit' } },
           endAdornment: <InputAdornment position="end" sx={{position:'absolute', right:4, m:0}}>
           <IconButton type="button" aria-controls={id}
             aria-label={showPassword ? 'Скрыть пароль' : 'Показать пароль'}
             onMouseDown={event=>event.preventDefault()} onClick={()=>setShowPassword(current=>!current)}>
             <SvgIcon fontSize="small" sx={{fill:'none',stroke:'currentColor',strokeWidth:1.8,strokeLinecap:'round',strokeLinejoin:'round'}}>
               <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/>
               <circle cx="12" cy="12" r="3"/>
               {!showPassword && <path d="M3 3 21 21"/>}
             </SvgIcon>
           </IconButton>
         </InputAdornment>}}}/>
  );
}
