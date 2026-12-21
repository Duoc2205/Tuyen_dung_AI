// Bố cục: khách thấy thanh trên cùng; người đã đăng nhập thấy thanh bên theo vai trò + chuông thông báo + menu tài khoản.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import type { LucideIcon } from "lucide-react"
import {
  Bell, Bookmark, Bot, BriefcaseBusiness, ChartColumn, ChartNoAxesCombined, CheckCheck, FileText, FlaskConical, LayoutDashboard, LogOut, Menu, Search, Send, Sparkles,
  Tags, UserRound, Users, X,
} from "lucide-react"
import { Suspense, useState } from "react"
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom"

import { ChatWidget } from "@/components/ChatWidget"
import { Loading } from "@/components/common"
import { Button, buttonVariants } from "@/components/ui/button"
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { api, type Notification, type Role } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { ROLE_LABEL, notificationText, timeAgo } from "@/lib/labels"
import { cn } from "@/lib/utils"

const NAV: Record<Role, { to: string; label: string; icon: LucideIcon }[]> = {
  candidate: [
    { to: "/candidate", label: "Tổng quan", icon: LayoutDashboard },
    { to: "/jobs", label: "Tìm việc làm", icon: Search },
    { to: "/market", label: "Thị trường việc làm", icon: ChartNoAxesCombined },
    { to: "/cvs", label: "CV của tôi", icon: FileText },
    { to: "/saved", label: "Việc đã lưu", icon: Bookmark },
    { to: "/applications", label: "Việc đã ứng tuyển", icon: Send },
    { to: "/skills", label: "Thử thêm kỹ năng", icon: FlaskConical },
    { to: "/chat", label: "Trợ lý AI", icon: Bot },
  ],
  recruiter: [
    { to: "/recruiter", label: "Tổng quan", icon: LayoutDashboard },
    { to: "/recruiter/jobs", label: "Tin tuyển dụng", icon: BriefcaseBusiness },
    { to: "/jobs", label: "Tin công khai", icon: Search },
    { to: "/market", label: "Thị trường việc làm", icon: ChartNoAxesCombined },
  ],
  admin: [
    { to: "/admin", label: "Thống kê", icon: ChartColumn },
    { to: "/admin/users", label: "Người dùng", icon: Users },
    { to: "/admin/jobs", label: "Tin tuyển dụng", icon: BriefcaseBusiness },
    { to: "/admin/categories", label: "Nhóm ngành", icon: Tags },
  ],
}

export function Brand({ className }: { className?: string }) {
  return (
    <Link to="/" className={cn("flex items-center gap-2 font-semibold tracking-tight", className)}>
      <span className="grid size-8 place-items-center rounded-lg bg-primary text-primary-foreground"><Sparkles className="size-4" /></span>
      <span className="whitespace-nowrap">Tuyển dụng <span className="text-primary">AI</span></span>
    </Link>
  )
}

export default function Layout() {
  const { user } = useAuth()
  return user ? <AppShell /> : <PublicShell />
}

function PublicShell() {
  return (
    <div className="min-h-screen bg-muted/40">
      <header className="sticky top-0 z-30 border-b bg-background/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center gap-4 px-4 sm:gap-8">
          <Brand />
          <nav className="hidden gap-1 text-sm sm:flex">
            <NavLink to="/jobs" className={({ isActive }) => cn("rounded-md px-3 py-2", isActive ? "text-primary" : "text-muted-foreground hover:text-foreground")}>
              Việc làm
            </NavLink>
            <NavLink to="/market" className={({ isActive }) => cn("rounded-md px-3 py-2", isActive ? "text-primary" : "text-muted-foreground hover:text-foreground")}>
              Thị trường
            </NavLink>
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <Link to="/login" className={buttonVariants({ variant: "ghost" })}>Đăng nhập</Link>
            <Link to="/register" className={buttonVariants()}>Đăng ký<span className="hidden sm:inline">&nbsp;miễn phí</span></Link>
          </div>
        </div>
      </header>
      <main><Suspense fallback={<Loading />}><Outlet /></Suspense></main>
      <footer className="border-t bg-background">
        <div className="mx-auto flex max-w-6xl flex-wrap justify-between gap-2 px-4 py-6 text-sm text-muted-foreground">
          <span>© {new Date().getFullYear()} Hệ thống tuyển dụng thông minh ứng dụng AI — đồ án tốt nghiệp, Trường Đại học Đại Nam</span>
          <span>AI chỉ hỗ trợ sàng lọc, gợi ý — không thay con người quyết định tuyển dụng · <Link to="/privacy" className="hover:text-foreground hover:underline">Chính sách dữ liệu</Link></span>
        </div>
      </footer>
    </div>
  )
}

function AppShell() {
  const { user } = useAuth()
  const [open, setOpen] = useState(false)
  const items = NAV[user!.role]
  const sidebar = (
    <nav className="grid gap-1 p-3">
      {items.map(({ to, label, icon: Icon }) => (
        <NavLink key={to} to={to} end onClick={() => setOpen(false)}
          className={({ isActive }) => cn("flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors",
            isActive ? "bg-sidebar-accent font-medium text-sidebar-accent-foreground" : "text-muted-foreground hover:bg-muted hover:text-foreground")}>
          <Icon className="size-4" />{label}
        </NavLink>
      ))}
    </nav>
  )
  return (
    <div className="min-h-screen bg-muted/40">
      {/* thanh bên cố định (màn hình rộng) */}
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-60 flex-col border-r bg-sidebar md:flex">
        <div className="flex h-16 items-center border-b px-5"><Brand /></div>
        <div className="px-6 pt-4 text-xs font-medium tracking-wider text-muted-foreground uppercase">{ROLE_LABEL[user!.role]}</div>
        {sidebar}
        <div className="mt-auto border-t p-4 text-xs text-muted-foreground">
          Thông tin cá nhân trong CV được ẩn danh trước khi AI xử lý (NĐ 13/2023/NĐ-CP).{" "}
          <Link to="/privacy" className="text-primary hover:underline">Chính sách dữ liệu</Link>
        </div>
      </aside>
      {/* thanh bên trượt (điện thoại) */}
      {open && (
        <div className="fixed inset-0 z-50 md:hidden">
          <div className="absolute inset-0 bg-black/30" onClick={() => setOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-64 bg-sidebar shadow-xl">
            <div className="flex h-16 items-center justify-between border-b px-5"><Brand />
              <Button variant="ghost" size="icon" onClick={() => setOpen(false)}><X /></Button></div>
            {sidebar}
          </aside>
        </div>
      )}
      <div className="md:pl-60">
        <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b bg-background/90 px-4 backdrop-blur md:px-8">
          <Button variant="ghost" size="icon" className="md:hidden" onClick={() => setOpen(true)} aria-label="Mở menu"><Menu /></Button>
          <div className="ml-auto flex items-center gap-2">
            <NotificationBell />
            <AccountMenu />
          </div>
        </header>
        <main className={cn("mx-auto grid max-w-6xl gap-6 px-4 py-6 md:px-8", user!.role === "candidate" && "pb-24")}><Suspense fallback={<Loading />}><Outlet /></Suspense></main>
      </div>
      {user!.role === "candidate" && <ChatWidget />}
    </div>
  )
}

function AccountMenu() {
  const { user, logout } = useAuth()
  const nav = useNavigate()
  const initials = user!.full_name.split(/\s+/).slice(-1)[0]?.[0]?.toUpperCase() ?? "?"
  return (
    <DropdownMenu>
      <DropdownMenuTrigger className="flex items-center gap-2 rounded-lg px-2 py-1.5 text-left hover:bg-muted">
        <span className="grid size-8 place-items-center rounded-full bg-primary/10 text-sm font-semibold text-primary">{initials}</span>
        <span className="hidden leading-tight sm:grid">
          <span className="text-sm font-medium">{user!.full_name}</span>
          <span className="text-xs text-muted-foreground">{ROLE_LABEL[user!.role]}</span>
        </span>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-52">
        <DropdownMenuItem onClick={() => nav("/profile")}><UserRound />Hồ sơ cá nhân</DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem variant="destructive" onClick={() => { logout(); nav("/login") }}><LogOut />Đăng xuất</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

function notificationLink(n: Notification) {
  if (n.type === "cv_parsed") return "/cvs"
  if (n.type === "new_application") return `/recruiter/applications/${n.data.application_id}`
  if (n.type === "interview_reminder" && n.data.for === "recruiter") return `/recruiter/applications/${n.data.application_id}`
  if (n.type === "application_status" || n.type.startsWith("interview")) return "/applications"
  if (n.type === "offer_response") return `/recruiter/applications/${n.data.application_id}`
  if (n.type === "job_closed") return "/recruiter/jobs"
  if (n.type === "job_match") return `/jobs/${n.data.job_id}`
  if (n.type === "application_withdrawn") return `/recruiter/jobs/${n.data.job_id}`
  return "/"
}

function NotificationBell() {
  const qc = useQueryClient()
  const nav = useNavigate()
  const q = useQuery({ queryKey: ["notifications"], queryFn: api.notifications, refetchInterval: 60_000 })
  const readAll = useMutation({ mutationFn: api.readAllNotifications, onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications"] }) })
  const unread = q.data?.unread ?? 0
  return (
    <DropdownMenu>
      <DropdownMenuTrigger className="relative grid size-9 place-items-center rounded-lg hover:bg-muted" aria-label="Thông báo">
        <Bell className="size-5" />
        {unread > 0 && (
          <span className="absolute top-1 right-1 grid min-w-4 place-items-center rounded-full bg-destructive px-1 text-[10px] font-semibold text-white">
            {unread > 9 ? "9+" : unread}
          </span>
        )}
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-80 p-0">
        <div className="flex items-center justify-between border-b px-3 py-2">
          <span className="text-sm font-semibold">Thông báo</span>
          {unread > 0 && (
            <button type="button" className="flex items-center gap-1 text-xs text-primary hover:underline" onClick={() => readAll.mutate()}>
              <CheckCheck className="size-3.5" />Đánh dấu đã đọc
            </button>
          )}
        </div>
        <div className="max-h-96 overflow-y-auto p-1">
          {q.data?.items.length ? q.data.items.map((n) => (
            <DropdownMenuItem key={n.id} className="items-start gap-2 px-2 py-2"
              onClick={() => { if (!n.read) api.readNotification(n.id).then(() => qc.invalidateQueries({ queryKey: ["notifications"] })); nav(notificationLink(n)) }}>
              <span className={cn("mt-1.5 size-2 shrink-0 rounded-full", n.read ? "bg-transparent" : "bg-primary")} />
              <span className="grid gap-0.5">
                <span className={cn("text-sm leading-snug", !n.read && "font-medium")}>{notificationText(n)}</span>
                <span className="text-xs text-muted-foreground">{timeAgo(n.created_at)}</span>
              </span>
            </DropdownMenuItem>
          )) : <p className="px-3 py-8 text-center text-sm text-muted-foreground">Chưa có thông báo</p>}
        </div>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
