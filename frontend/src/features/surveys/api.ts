import { apiFetch, apiList, ApiError } from '../../api/client';

type FeedbackRole = 'mentor' | 'mentee' | null;
export type Template = {feedback_role:FeedbackRole;id:number;created_by:number|null;title:string;target_role:'employee'|'mentor'|'mentee'|'all';purpose:string;is_active:boolean;question_count:number;used:boolean};
export type Question = {id:number;position:number;question_text:string;answer_type:'scale'|'numeric'|'text';scale_min:number|null;scale_max:number|null};
export type Answer = {question:number;question_text?:string;numeric_answer?:string|null;text_answer?:string|null};
export type SurveyResponse = {template_title:string;feedback_role:FeedbackRole;id:number;assignment:number|null;template:number;respondent:number;respondent_name:string;program:number|null;program_title:string|null;pair:number|null;pair_label:string|null;phase:'baseline'|'followup';submitted_at:string;answers:Answer[]};
export type SurveyInput = {assignment:number;template:number;phase:'baseline'|'followup';program?:number|null;pair?:number|null;answers:{question:number;numeric_answer?:number;text_answer?:string}[]};
const base = '/api/v1/surveys/' as const;
export const listTemplates = () => apiList<Template>(`${base}templates/`);
export const getTemplate = (id:number) => apiFetch<Template>(`${base}templates/${id}/`);
export const newTemplate = (data:Pick<Template,'title'|'target_role'|'purpose'|'is_active'>) => apiFetch<Template>(`${base}templates/`,{method:'POST',body:JSON.stringify(data)});
export const changeTemplate = (id:number,data:Partial<Pick<Template,'title'|'target_role'|'purpose'|'is_active'>>) => apiFetch<Template>(`${base}templates/${id}/`,{method:'PATCH',body:JSON.stringify(data)});
export const getQuestions = (id:number) => apiFetch<Question[]>(`${base}templates/${id}/questions/`);
export const newQuestion = (template:number,data:Omit<Question,'id'>) => apiFetch<Question>(`${base}templates/${template}/questions/`,{method:'POST',body:JSON.stringify(data)});
export const changeQuestion = (template:number,id:number,data:Partial<Omit<Question,'id'>>) => apiFetch<Question>(`${base}templates/${template}/questions/${id}/`,{method:'PATCH',body:JSON.stringify(data)});
export const removeQuestion = (template:number,id:number) => apiFetch<void>(`${base}templates/${template}/questions/${id}/`,{method:'DELETE'});
export const listResponses = () => apiList<SurveyResponse>(`${base}responses/`);
export const getResponse = (id:number) => apiFetch<SurveyResponse>(`${base}responses/${id}/`);
export const submitSurvey = (data:SurveyInput) => apiFetch<SurveyResponse | {submitted:true}>(`${base}responses/`,{method:'POST',body:JSON.stringify(data)});
export function readableError(error:unknown) {
  if (error instanceof ApiError) {
    if (typeof error.details === 'string') return error.details;
    if (error.details && typeof error.details === 'object') return Object.entries(error.details as Record<string,unknown>).map(([k,v])=>`${k}: ${Array.isArray(v)?v.join(', '):JSON.stringify(v)}`).join('; ');
    return `Ошибка сервера (${error.status})`;
  }
  return 'Не удалось выполнить действие. Попробуйте ещё раз.';
}

export type Comparison = {employee_id:number;template_id:number;program_id:number|null;pair_id:number|null;baseline_id:number|null;followup_id:number|null;baseline_count:number;followup_count:number;status:'ready'|'missing_baseline'|'missing_followup';numeric_count:number;average_baseline:string|null;average_followup:string|null;average_delta:string|null;numeric:{question_id:number;question_text:string;answer_type:'scale'|'numeric';scale_min:number|null;scale_max:number|null;baseline:string;followup:string;delta:string;direction:'increase'|'decrease'|'unchanged'}[];text:{question_id:number;question_text:string;baseline:string;followup:string}[]};
export const getComparison = (filters:{employee_id:number;template_id:number;program_id?:number|null;pair_id?:number|null;baseline_id?:number;followup_id?:number}) => {
  const q = new URLSearchParams();
  Object.entries(filters).forEach(([key,value])=>{if(value!==null && value!==undefined)q.set(key,String(value))});
  return apiFetch<Comparison>(`${base}comparison/?${q}`);
};


export type Assignment = {feedback_role:FeedbackRole;id:number;template:number;template_title:string;assigned_by:number;assigned_by_name:string;respondent:number;program:number|null;program_title:string|null;pair:number|null;phase:'baseline'|'followup';status:'pending'|'completed'|'cancelled';starts_at:string|null;due_at:string|null;created_at:string;completed_at:string|null};
export type SurveyEmployee = {id:number;full_name:string};
export type SurveyProgram = {id:number;title:string;status:string};
export type SurveyPair = {
  id:number;
  mentor:number;
  mentee:number;
  mentor_name:string;
  mentee_name:string;
  program:number;
  program_title:string;
  status:string;
};
export const searchSurveyEmployees = (search:string) =>
  apiFetch<SurveyEmployee[]>(`/api/v1/employees/search/?scope=survey_assignments&search=${encodeURIComponent(search)}`);
export const listSurveyPrograms = () =>
  apiList<SurveyProgram>('/api/v1/mentoring/programs/');
export const listSurveyPairs = () =>
  apiList<SurveyPair>('/api/v1/mentoring/pairs/');

export type AccessGrant = {id:number;grantee:number;respondent:number;program:number|null;pair:number|null;granted_by:number;can_view_answers:boolean;expires_at:string|null;revoked_at:string|null;created_at:string};
export const listAssignments = () => apiList<Assignment>(`${base}assignments/`);
export const createAssignment = (data:{result_recipients?:number[];template:number;respondent:number;program?:number|null;pair?:number|null;phase:'baseline'|'followup';starts_at?:string|null;due_at?:string|null}) => apiFetch<Assignment>(`${base}assignments/`,{method:'POST',body:JSON.stringify(data)});
export const cancelAssignment = (id:number) => apiFetch<Assignment>(`${base}assignments/${id}/cancel/`,{method:'POST'});
export const listGrants = () => apiList<AccessGrant>(`${base}access-grants/`);
export const createGrant = (data:{respondent:number;grantee:number;program?:number|null;pair?:number|null;expires_at?:string|null;can_view_answers:boolean}) => apiFetch<AccessGrant>(`${base}access-grants/`,{method:'POST',body:JSON.stringify(data)});
export const revokeGrant = (id:number) => apiFetch<AccessGrant>(`${base}access-grants/${id}/revoke/`,{method:'POST'});
