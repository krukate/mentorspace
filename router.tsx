import { createBrowserRouter, Navigate, Outlet, useLocation } from 'react-router-dom';
import { Box, CircularProgress, Container, Typography } from '@mui/material';
import { useAuth } from './auth';
import type { Role } from '../api/auth';
import { AppLayout } from '../components/AppLayout';
import { lazy, Suspense } from 'react';
import { PageLoading } from '../components/ui';
const SurveyComparisonPage = lazy(() => import('../pages/SurveyComparisonPage').then(m => ({default:m.SurveyComparisonPage})));
const SurveyAssignmentsPage = lazy(() => import('../pages/SurveyAssignmentsPage').then(m => ({default:m.SurveyAssignmentsPage})));
const SurveysPage = lazy(() => import('../pages/SurveysPage').then(m => ({default:m.SurveysPage})));
const SurveyFillPage = lazy(() => import('../pages/SurveyFillPage').then(m => ({default:m.SurveyFillPage})));
const SurveyResultPage = lazy(() => import('../pages/SurveyResultPage').then(m => ({default:m.SurveyResultPage})));
const SurveyAdminPage = lazy(() => import('../pages/SurveyAdminPage').then(m => ({default:m.SurveyAdminPage})));
const StaffEmployeesPage = lazy(() => import('../pages/StaffEmployeesPage').then(m => ({ default: m.StaffEmployeesPage })));
const NotificationsPage = lazy(() => import('../pages/NotificationsPage').then(m => ({ default: m.NotificationsPage })));
const AuditPage = lazy(() => import('../pages/AuditPage').then(m => ({ default: m.AuditPage })));
const MentoringReportPage = lazy(() => import('../pages/MentoringReportPage').then(m => ({ default: m.MentoringReportPage })));
const ExtendedFeaturesPage = lazy(() => import('../pages/ExtendedFeaturesPage').then(m => ({default:m.ExtendedFeaturesPage})));
const LoginPage = lazy(() => import('../pages/LoginPage').then(m => ({default:m.LoginPage})));
const InitialPasswordPage = lazy(() => import('../pages/InitialPasswordPage').then(m => ({ default: m.InitialPasswordPage })));
const DashboardPage = lazy(() => import('../pages/DashboardPage').then(m => ({default:m.DashboardPage})));
const ProfilePage = lazy(() => import('../pages/ProfilePage').then(m => ({default:m.ProfilePage})));
const EmployeePage = lazy(() => import('../pages/EmployeePage').then(m => ({default:m.EmployeePage})));
const CompetenciesPage = lazy(() => import('../pages/CompetenciesPage').then(m => ({default:m.CompetenciesPage})));
const PlansPage = lazy(() => import('../pages/PlansPage').then(m => ({default:m.PlansPage})));
const PlanDetailPage = lazy(() => import('../pages/PlanDetailPage').then(m => ({default:m.PlanDetailPage})));
const MentoringPage = lazy(() => import('../pages/MentoringPage').then(m => ({default:m.MentoringPage})));
const PlanFormPage = lazy(() => import('../pages/PlanFormPage').then(m => ({default:m.PlanFormPage})));
const MyDevelopmentTasksPage = lazy(() => import('../pages/MyDevelopmentTasksPage').then(m => ({default:m.MyDevelopmentTasksPage})));
const ProgramDetailPage = lazy(() => import('../pages/ProgramDetailPage').then(m => ({default:m.ProgramDetailPage})));
const MentorsPage = lazy(() => import('../pages/MentorsPage').then(m => ({default:m.MentorsPage})));
const MentoringPairsPage = lazy(() => import('../pages/MentoringPairsPage').then(m => ({default:m.MentoringPairsPage})));
const MentoringSessionsPage = lazy(() => import('../pages/MentoringSessionsPage').then(m => ({default:m.MentoringSessionsPage})));
const MentoringTasksPage = lazy(() => import('../pages/MentoringTasksPage').then(m => ({default:m.MentoringTasksPage})));
const PairDetailPage = lazy(() => import('../pages/PairDetailPage').then(m => ({default:m.PairDetailPage})));
function Load({children}:{children:React.ReactNode}) {return <Suspense fallback={<PageLoading/>}>{children}</Suspense>}

function RequireAuth({ roles }: { roles?: Role[] }) {
  const { user, loading, hasRole } = useAuth();
  const location = useLocation();
  if (loading) return <Box sx={{ display: 'flex', justifyContent: 'center', pt: 8 }}><CircularProgress /></Box>;
  if (!user) return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  if (user.must_change_password) return <Navigate to="/change-initial-password" replace />;
  if (roles && !hasRole(...roles)) return <Container sx={{ py: 6 }}><Typography variant="h5">Доступ запрещён</Typography></Container>;
  return <Outlet />;
}
function RequireSurveysAdmin({children}:{children:React.ReactNode}) { const {hasRole}=useAuth();return hasRole('hr','admin','mentor')?<>{children}</>:<Typography color="error">Доступ к управлению анкетами запрещён</Typography> }
function RootRedirect() { const { user, loading } = useAuth(); if (loading) return <CircularProgress />; return <Navigate to={user ? '/dashboard' : '/login'} replace />; }

export const router = createBrowserRouter([
  { path: '/', element: <RootRedirect /> },
  { path: '/login', element: <Load><LoginPage /></Load> },
  { path: '/change-initial-password', element: <Load><InitialPasswordPage /></Load> },
  { element: <RequireAuth />, children: [
    { element: <AppLayout />, children: [
      { path: '/surveys/assignments', element: <RequireSurveysAdmin><Load><SurveyAssignmentsPage /></Load></RequireSurveysAdmin> },
      { path: '/surveys/comparison', element: <Load><SurveyComparisonPage /></Load> },
      { path: '/surveys', element: <Load><SurveysPage /></Load> },
      { path: '/surveys/admin', element: <RequireSurveysAdmin><Load><SurveyAdminPage /></Load></RequireSurveysAdmin> },
      { path: '/surveys/:id/fill', element: <Load><SurveyFillPage /></Load> },
      { path: '/surveys/results/:id', element: <Load><SurveyResultPage /></Load> },
      { path: '/administration', element: <Navigate to="/administration/employees" replace /> },
      { path: '/administration/employees', element: <Load><StaffEmployeesPage /></Load> },
      { path: '/administration/audit', element: <Load><AuditPage /></Load> },
      { path: '/additional', element: <Load><ExtendedFeaturesPage /></Load> },
      { path: '/notifications', element: <Load><NotificationsPage /></Load> },
      { path: '/dashboard', element: <Load><DashboardPage /></Load> },
      { path: '/profile/competencies', element: <Load><CompetenciesPage /></Load> },
      { path: '/profile', element: <Load><ProfilePage /></Load> },
      { path: '/competencies', element: <Load><CompetenciesPage /></Load> },
      { path: '/assessments', element: <Load><CompetenciesPage /></Load> },
      { path: '/plans', element: <Load><PlansPage /></Load> },
      { path: '/plans/new', element: <Navigate to="/mentoring/pairs" replace /> },
      { path: '/plans/:id/edit', element: <Load><PlanFormPage /></Load> },
      { path: '/plans/tasks', element: <Load><MyDevelopmentTasksPage /></Load> },
      { path: '/plans/control', element: <Navigate to="/plans" replace /> },
      { path: '/plans/:id', element: <Load><PlanDetailPage /></Load> },
      { path: '/mentoring/programs', element: <Load><MentoringPage /></Load> },
      { path: '/mentoring/reports', element: <Load><MentoringReportPage /></Load> },
      { path: '/mentoring/programs/:id', element: <Load><ProgramDetailPage /></Load> },
      { path: '/mentoring/mentors', element: <Load><MentorsPage /></Load> },
      { path: '/mentoring/pairs', element: <Load><MentoringPairsPage /></Load> },
      { path: '/mentoring/assign', element: <Load><MentoringPairsPage /></Load> },
      { path: '/mentoring/sessions', element: <Load><MentoringSessionsPage /></Load> },
      { path: '/mentoring/tasks', element: <Load><MentoringTasksPage /></Load> },
      { path: '/mentoring/my-pairs', element: <Navigate to="/mentoring/pairs?scope=mine" replace /> },
      { path: '/mentoring/pairs/:id', element: <Load><PairDetailPage /></Load> },
    ] },
  ] },
  { element: <RequireAuth roles={['employee', 'mentor', 'manager', 'hr', 'admin']} />, children: [
    { element: <AppLayout />, children: [ { path: '/employees/:id', element: <Load><EmployeePage /></Load> } ] },
  ] },
  { path: '*', element: <Navigate to="/" replace /> },
]);
