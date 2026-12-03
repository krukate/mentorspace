import { SvgIcon, type SvgIconProps } from '@mui/material';
export type IconName='home'|'users'|'skill'|'plan'|'mentor'|'profile'|'calendar'|'check'|'pairs'|'list'|'menu'|'collapse'|'logout'|'chevron'|'arrow'|'search'|'bell'|'message';
const paths:Record<IconName,string>={
 message:'M3 4h18v13H9l-6 4V4z',
 bell:'M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9m-8 12a2 2 0 0 0 4 0',
 home:'M3 10.5 12 3l9 7.5V21h-6v-7H9v7H3z',
 users:'M16 20v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2m7-9a4 4 0 1 0 0-8 4 4 0 0 0 0 8m13 9v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75',
 skill:'M12 2 4 6v6c0 5 3.4 8 8 10 4.6-2 8-5 8-10V6zm-3 10 2 2 4-4',
 plan:'M8 3h11a2 2 0 0 1 2 2v15a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zm2 5h7m-7 4h7m-7 4h5M3 8h3M3 13h3',
 mentor:'M12 3 2 8l10 5 10-5-10-5zm-7 8v5c4 4 10 4 14 0v-5M22 8v8',
 profile:'M20 21v-2a8 8 0 0 0-16 0v2m8-10a4 4 0 1 0 0-8 4 4 0 0 0 0 8',
 calendar:'M3 6h18v15H3zM7 3v6m10-6v6M3 11h18',
 check:'M4 12l5 5L20 6',pairs:'M7 7h5v5H7zm5 5 3 3m0 0h5v5h-5zm-6 0-3 3m0 0H3v5h5z',
 list:'M8 6h13M8 12h13M8 18h13M3 6h1M3 12h1M3 18h1',menu:'M4 6h16M4 12h16M4 18h16',
 collapse:'M15 5 8 12l7 7',logout:'M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4m7 14 5-5-5-5m5 5H9',
 chevron:'M9 18l6-6-6-6',arrow:'M5 12h14m-6-6 6 6-6 6',search:'M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16m6-2 5 5'
};
export function NavigationIcon({name,...props}:SvgIconProps&{name:IconName}){return <SvgIcon {...props} sx={[{fill:'none',stroke:'currentColor',strokeWidth:1.8,strokeLinecap:'round',strokeLinejoin:'round'},props.sx] as SvgIconProps['sx']}><path d={paths[name]}/></SvgIcon>}
