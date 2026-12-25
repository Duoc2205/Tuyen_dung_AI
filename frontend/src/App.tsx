import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { lazy, type ReactNode } from "react"
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom"

import Layout from "@/components/Layout"
import { Toaster } from "@/components/ui/sonner"
import type { Role } from "@/lib/api"
import { AuthProvider, useAuth } from "@/lib/auth"
import { HOME, LoginPage, RegisterPage } from "@/pages/Auth"
import { HomePage } from "@/pages/home"

// Tách mã theo phân hệ: trang chủ/đăng nhập tải ngay, các phân hệ (kèm Recharts) tải khi mở
const candidate = () => import("@/pages/candidate")
const recruiter = () => import("@/pages/recruiter")
const admin = () => import("@/pages/admin")
const JobsPage = lazy(() => candidate().then((m) => ({ default: m.JobsPage })))
const JobDetailPage = lazy(() => candidate().then((m) => ({ default: m.JobDetailPage })))
const CandidateDashboard = lazy(() => candidate().then((m) => ({ default: m.CandidateDashboard })))
const CVsPage = lazy(() => candidate().then((m) => ({ default: m.CVsPage })))
const ApplicationsPage = lazy(() => candidate().then((m) => ({ default: m.ApplicationsPage })))
const SavedJobsPage = lazy(() => candidate().then((m) => ({ default: m.SavedJobsPage })))
const MarketPage = lazy(() => import("@/pages/market").then((m) => ({ default: m.MarketPage })))
const SkillsLabPage = lazy(() => import("@/pages/skills").then((m) => ({ default: m.SkillsLabPage })))
const ChatPage = lazy(() => import("@/pages/chat").then((m) => ({ default: m.ChatPage })))
const PrivacyPage = lazy(() => import("@/pages/privacy").then((m) => ({ default: m.PrivacyPage })))
const ProfilePage = lazy(() => import("@/pages/profile").then((m) => ({ default: m.ProfilePage })))
const RecruiterDashboard = lazy(() => recruiter().then((m) => ({ default: m.RecruiterDashboard })))
const MyJobsPage = lazy(() => recruiter().then((m) => ({ default: m.MyJobsPage })))
const ApplicantsPage = lazy(() => recruiter().then((m) => ({ default: m.ApplicantsPage })))
const ApplicantDetailPage = lazy(() => recruiter().then((m) => ({ default: m.ApplicantDetailPage })))
const InterviewsPage = lazy(() => recruiter().then((m) => ({ default: m.InterviewsPage })))
const RecruiterReportPage = lazy(() => import("@/pages/reports").then((m) => ({ default: m.RecruiterReportPage })))
const InterviewRoomPage = lazy(() => import("@/pages/interview").then((m) => ({ default: m.InterviewRoomPage })))
const AdminDashboard = lazy(() => admin().then((m) => ({ default: m.AdminDashboard })))
const AdminUsers = lazy(() => admin().then((m) => ({ default: m.AdminUsers })))
const AdminJobs = lazy(() => admin().then((m) => ({ default: m.AdminJobs })))
const AdminCategories = lazy(() => admin().then((m) => ({ default: m.AdminCategories })))

const qc = new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } } })

// Chặn route theo vai trò (backend vẫn kiểm tra quyền lần nữa ở mọi API)
function Guard({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) return null
  if (!user) return <Navigate to="/login" replace />
  if (!roles.includes(user.role)) return <Navigate to={HOME[user.role]} replace />
  return children
}

function Home() {
  const { user, loading } = useAuth()
  if (loading) return null
  return user ? <Navigate to={HOME[user.role]} replace /> : <HomePage />
}

export default function App() {
  return (
    <QueryClientProvider client={qc}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route element={<Layout />}>
              <Route index element={<Home />} />
              <Route path="login" element={<LoginPage />} />
              <Route path="register" element={<RegisterPage />} />
              <Route path="privacy" element={<PrivacyPage />} />
              <Route path="jobs" element={<JobsPage />} />
              <Route path="jobs/:id" element={<JobDetailPage />} />
              <Route path="market" element={<MarketPage />} />
              <Route path="profile" element={<Guard roles={["candidate", "recruiter", "admin"]}><ProfilePage /></Guard>} />
              <Route path="candidate" element={<Guard roles={["candidate"]}><CandidateDashboard /></Guard>} />
              <Route path="cvs" element={<Guard roles={["candidate"]}><CVsPage /></Guard>} />
              <Route path="applications" element={<Guard roles={["candidate"]}><ApplicationsPage /></Guard>} />
              <Route path="saved" element={<Guard roles={["candidate"]}><SavedJobsPage /></Guard>} />
              <Route path="skills" element={<Guard roles={["candidate"]}><SkillsLabPage /></Guard>} />
              <Route path="chat" element={<Guard roles={["candidate"]}><ChatPage /></Guard>} />
              <Route path="recruiter" element={<Guard roles={["recruiter"]}><RecruiterDashboard /></Guard>} />
              <Route path="recruiter/applications/:id" element={<Guard roles={["recruiter"]}><ApplicantDetailPage /></Guard>} />
              <Route path="recruiter/applications/:id/interviews/:iid" element={<Guard roles={["recruiter"]}><InterviewRoomPage /></Guard>} />
              <Route path="recruiter/jobs" element={<Guard roles={["recruiter"]}><MyJobsPage /></Guard>} />
              <Route path="recruiter/interviews" element={<Guard roles={["recruiter"]}><InterviewsPage /></Guard>} />
              <Route path="recruiter/reports" element={<Guard roles={["recruiter"]}><RecruiterReportPage /></Guard>} />
              <Route path="recruiter/jobs/:id" element={<Guard roles={["recruiter"]}><ApplicantsPage /></Guard>} />
              <Route path="admin" element={<Guard roles={["admin"]}><AdminDashboard /></Guard>} />
              <Route path="admin/users" element={<Guard roles={["admin"]}><AdminUsers /></Guard>} />
              <Route path="admin/jobs" element={<Guard roles={["admin"]}><AdminJobs /></Guard>} />
              <Route path="admin/categories" element={<Guard roles={["admin"]}><AdminCategories /></Guard>} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        </BrowserRouter>
        <Toaster richColors />
      </AuthProvider>
    </QueryClientProvider>
  )
}
