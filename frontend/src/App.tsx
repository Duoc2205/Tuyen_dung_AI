import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import type { ReactNode } from "react"
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom"

import Layout from "@/components/Layout"
import { Toaster } from "@/components/ui/sonner"
import type { Role } from "@/lib/api"
import { AuthProvider, useAuth } from "@/lib/auth"
import { AdminDashboard, AdminUsers } from "@/pages/admin"
import { HOME, LoginPage, RegisterPage } from "@/pages/Auth"
import { ApplicationsPage, CVsPage, JobsPage } from "@/pages/candidate"
import { ChatPage } from "@/pages/chat"
import { ApplicantsPage, MyJobsPage } from "@/pages/recruiter"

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
  return <Navigate to={user ? HOME[user.role] : "/jobs"} replace />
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
              <Route path="jobs" element={<JobsPage />} />
              <Route path="cvs" element={<Guard roles={["candidate"]}><CVsPage /></Guard>} />
              <Route path="applications" element={<Guard roles={["candidate"]}><ApplicationsPage /></Guard>} />
              <Route path="chat" element={<Guard roles={["candidate"]}><ChatPage /></Guard>} />
              <Route path="recruiter/jobs" element={<Guard roles={["recruiter"]}><MyJobsPage /></Guard>} />
              <Route path="recruiter/jobs/:id" element={<Guard roles={["recruiter"]}><ApplicantsPage /></Guard>} />
              <Route path="admin" element={<Guard roles={["admin"]}><AdminDashboard /></Guard>} />
              <Route path="admin/users" element={<Guard roles={["admin"]}><AdminUsers /></Guard>} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        </BrowserRouter>
        <Toaster richColors />
      </AuthProvider>
    </QueryClientProvider>
  )
}
