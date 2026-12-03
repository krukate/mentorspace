import { apiFetch, apiList } from '../../api/client';
export const endpoint = (path: string) => `/api/v1/mentoring/${path}` as `/api/${string}`;
export const list = <T,>(path: string) => apiList<T>(endpoint(path));
export const send = <T,>(path:string,method:'POST'|'PATCH',values:object)=>apiFetch<T>(endpoint(path),{method,body:JSON.stringify(values)});
export type Program = {id:number;publish_pairs_at:string|null;code:string;title:string;description:string;objectives:string;requirements:string;program_type:string;status:string;start_date:string;end_date:string|null;responsible:number|null};
export type Pair = {mentee_manager:number|null;id:number;plan_id:number|null;program:number;program_title:string;mentor:number;mentor_name:string;mentee:number;mentee_name:string;status:string;started_at:string;ended_at:string|null;end_reason:string|null};
export type Task = {id:number;pair:number;title:string;description:string;status:string;due_at:string|null;acceptance_criteria:string|null;goal:number|null;activity:number|null};
export type Session = {id:number;pair:number;topic:string;agenda:string;format:string;planned_at:string;actual_at:string|null;status:string;outcome_summary:string|null};
export type Profile = {id:number;employee:number;employee_name:string;specialization:string;experience:string;capacity:number;active_pairs:number;is_available:boolean;competencies:{competency:number;proficiency_level:number}[]};
