import { Link, NavLink, Outlet, useNavigate } from "react-router-dom"

import { Button, buttonVariants } from "@/components/ui/button"
import { useAuth } from "@/lib/auth"
import { ROLE_LABEL } from "@/lib/labels"
import type { Role } from "@/lib/api"

const NAV: Record<Role, { to: string; label: string }[]> = {
  candidate: [
    { to: "/jobs", label: "Việc làm" },
    { to: "/cvs", label: "CV của tôi" },
    { to: "/applications", label: "Đơn ứng tuyển" },
    { to: "/chat", label: "Trợ lý AI" },
  ],
  recruiter: [
    { to: "/recruiter/jobs", label: "Tin tuyển dụng" },
    { to: "/jobs", label: "Xem tin công khai" },
  ],
  admin: [
    { to: "/admin", label: "Thống kê" },
    { to: "/admin/users", label: "Người dùng" },
  ],
}

export default function Layout() {
  const { user, logout } = useAuth()
  const nav = useNavigate()
  return (
    <div className="min-h-screen bg-muted/30">
      <header className="border-b bg-background">
        <div className="mx-auto flex h-14 max-w-6xl items-center gap-6 px-4">
          <Link to="/" className="font-semibold">TĐ-AI · Tuyển dụng thông minh</Link>
          <nav className="flex gap-1 text-sm">
            {(user ? NAV[user.role] : [{ to: "/jobs", label: "Việc làm" }]).map((n) => (
              <NavLink key={n.to} to={n.to} end
                className={({ isActive }) => `rounded-md px-3 py-1.5 ${isActive ? "bg-muted font-medium" : "text-muted-foreground hover:text-foreground"}`}>
                {n.label}
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-3 text-sm">
            {user ? (
              <>
                <span className="text-muted-foreground">{user.full_name} · {ROLE_LABEL[user.role]}</span>
                <Button variant="outline" size="sm" onClick={() => { logout(); nav("/login") }}>Đăng xuất</Button>
              </>
            ) : (
              <>
                <Link to="/login" className={buttonVariants({ variant: "ghost", size: "sm" })}>Đăng nhập</Link>
                <Link to="/register" className={buttonVariants({ size: "sm" })}>Đăng ký</Link>
              </>
            )}
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6">
        <Outlet />
      </main>
    </div>
  )
}
