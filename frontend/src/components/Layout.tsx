// Bố cục: khách thấy thanh trên cùng; người đã đăng nhập thấy thanh bên theo vai trò + chuông thông báo + menu tài khoản.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import type { LucideIcon } from "lucide-react"
import {
  Bell, Bookmark, Bot, BriefcaseBusiness, CalendarDays, ChartColumn, ChartNoAxesCombined, CheckCheck, FileText, FlaskConical, LayoutDashboard, LogOut, Menu, Search, Send, ShieldCheck, Sparkles,
  Tags, UserRound, Users, X,
} from "lucide-react"
import { Suspense, useState, type FormEvent } from "react"
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom"

import { ChatWidget } from "@/components/ChatWidget"
import { Loading } from "@/components/common"
import { Button, buttonVariants } from "@/components/ui/button"
import { ErrorBoundary } from "@/components/ErrorBoundary"
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { api, type Notification, type Role } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { ROLE_LABEL, SOURCE_HOME, SOURCE_LABEL, notificationText, timeAgo } from "@/lib/labels"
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
    { to: "/recruiter/interviews", label: "Lịch phỏng vấn", icon: CalendarDays },
    { to: "/recruiter/reports", label: "Báo cáo tuyển dụng", icon: ChartColumn },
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

export function Brand({ className, dark }: { className?: string; dark?: boolean }) {
  return (
    <Link to="/" className={cn("flex items-center gap-2.5 font-heading font-semibold tracking-tight", className)}>
      <span className="relative grid size-8 place-items-center rounded-xl bg-gradient-to-br from-primary to-violet-500 text-white shadow-lg shadow-primary/30">
        <Sparkles className="size-4" />
        <span className={cn("absolute -top-0.5 -right-0.5 size-2.5 rounded-full bg-warm ring-2", dark ? "ring-sidebar" : "ring-background")} />
      </span>
      <span className="whitespace-nowrap">Tuyển dụng <span className={dark ? "text-glow" : "text-primary"}>AI</span></span>
    </Link>
  )
}

export default function Layout() {
  const { user } = useAuth()
  return user ? <AppShell /> : <PublicShell />
}

function PublicShell() {
  const { pathname } = useLocation()
  const link = ({ isActive }: { isActive: boolean }) =>
    cn("rounded-full px-3.5 py-1.5 transition-colors", isActive ? "bg-accent font-medium text-accent-foreground" : "text-muted-foreground hover:text-foreground")
  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-30 border-b bg-background/75 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-6xl items-center gap-4 px-4 sm:gap-8">
          <Brand />
          <nav className="hidden gap-1 text-sm sm:flex">
            <NavLink to="/jobs" className={link}>Việc làm</NavLink>
            <NavLink to="/market" className={link}>Thị trường</NavLink>
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <Link to="/login" className={buttonVariants({ variant: "ghost" })}>Đăng nhập</Link>
            <Link to="/register" className={cn(buttonVariants(), "shadow-md shadow-primary/25")}>Đăng ký<span className="hidden sm:inline">&nbsp;miễn phí</span></Link>
          </div>
        </div>
      </header>
      <main key={pathname} className="animate-in fade-in duration-300"><ErrorBoundary><Suspense fallback={<Loading />}><Outlet /></Suspense></ErrorBoundary></main>
      <footer className="bg-hero">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 py-12 sm:grid-cols-2 lg:grid-cols-[1.4fr_1fr_1fr]">
          <div className="grid content-start gap-3">
            <Brand dark className="text-white" />
            <p className="max-w-sm text-sm text-white/65">
              Hệ thống tuyển dụng thông minh ứng dụng AI phân tích hồ sơ ứng viên — đồ án tốt nghiệp, Trường Đại học Đại Nam.
            </p>
          </div>
          <div className="grid content-start gap-2 text-sm">
            <span className="font-heading font-semibold text-white">Khám phá</span>
            <Link to="/jobs" className="text-white/65 hover:text-white">Việc làm đang tuyển</Link>
            <Link to="/market" className="text-white/65 hover:text-white">Thị trường việc làm</Link>
            <Link to="/register" className="text-white/65 hover:text-white">Tạo tài khoản ứng viên</Link>
            <Link to="/register?role=recruiter" className="text-white/65 hover:text-white">Đăng tin tuyển dụng</Link>
          </div>
          <div className="grid content-start gap-2 text-sm">
            <span className="font-heading font-semibold text-white">Cam kết</span>
            <span className="flex items-start gap-2 text-white/65"><ShieldCheck className="mt-0.5 size-4 shrink-0 text-warm" />CV được ẩn danh trước khi AI xử lý (NĐ 13/2023/NĐ-CP)</span>
            <span className="flex items-start gap-2 text-white/65"><Sparkles className="mt-0.5 size-4 shrink-0 text-warm" />AI chỉ hỗ trợ sàng lọc, gợi ý — con người quyết định tuyển dụng</span>
            <Link to="/privacy" className="text-white/65 hover:text-white">Chính sách dữ liệu</Link>
          </div>
        </div>
        <div className="border-t border-white/10">
          <p className="mx-auto max-w-6xl px-4 py-4 text-xs text-white/50">© {new Date().getFullYear()} Tuyển dụng AI · Dữ liệu tin tuyển dụng: VietJobs; việc làm từ trang khác lấy qua API công khai của{" "}
            {Object.entries(SOURCE_LABEL).map(([k, name], i) => (
              <span key={k}>{i ? ", " : ""}<a href={SOURCE_HOME[k]} target="_blank" rel="noopener noreferrer" className="underline hover:text-white">{name}</a></span>
            ))}</p>
        </div>
      </footer>
    </div>
  )
}

function AppShell() {
  const { user } = useAuth()
  const { pathname } = useLocation()
  const [open, setOpen] = useState(false)
  const items = NAV[user!.role]
  const sidebar = (
    <>
      <div className="px-5 pt-5 pb-2">
        <span className="rounded-full bg-white/8 px-2.5 py-1 text-[11px] font-medium tracking-wider text-sidebar-foreground uppercase ring-1 ring-white/10">
          {ROLE_LABEL[user!.role]}
        </span>
      </div>
      <nav className="grid gap-0.5 p-3">
        {items.map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to} end onClick={() => setOpen(false)}
            className={({ isActive }) => cn("relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors",
              isActive
                ? "bg-sidebar-accent font-medium text-sidebar-accent-foreground before:absolute before:top-1/2 before:left-0 before:h-5 before:w-1 before:-translate-y-1/2 before:rounded-r-full before:bg-warm"
                : "text-sidebar-foreground/75 hover:bg-white/5 hover:text-white")}>
            {({ isActive }) => <><Icon className={cn("size-4", isActive && "text-warm")} />{label}</>}
          </NavLink>
        ))}
      </nav>
    </>
  )
  return (
    <div className="min-h-screen bg-background">
      {/* thanh bên cố định (màn hình rộng): nền mực + quầng sáng */}
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-60 flex-col overflow-hidden bg-sidebar text-sidebar-foreground md:flex">
        <div className="pointer-events-none absolute inset-x-0 top-0 h-72 bg-[radial-gradient(90%_70%_at_0%_0%,oklch(0.55_0.22_286/0.35),transparent)]" aria-hidden />
        <div className="relative flex h-16 items-center border-b border-sidebar-border px-5"><Brand dark className="text-white" /></div>
        <div className="relative">{sidebar}</div>
        <div className="relative mt-auto p-3">
          <div className="grid gap-1.5 rounded-xl bg-white/5 p-3 text-xs text-sidebar-foreground/80 ring-1 ring-white/10">
            <span className="flex items-center gap-1.5 font-medium text-white"><ShieldCheck className="size-4 text-warm" />Dữ liệu được bảo vệ</span>
            Thông tin cá nhân trong CV được ẩn danh trước khi AI xử lý (NĐ 13/2023/NĐ-CP).
            <Link to="/privacy" className="text-warm hover:underline">Chính sách dữ liệu</Link>
          </div>
        </div>
      </aside>
      {/* thanh bên trượt (điện thoại) */}
      {open && (
        <div className="fixed inset-0 z-50 md:hidden">
          <div className="absolute inset-0 bg-black/40" onClick={() => setOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-64 bg-sidebar text-sidebar-foreground shadow-xl">
            <div className="flex h-16 items-center justify-between border-b border-sidebar-border px-5"><Brand dark className="text-white" />
              <Button variant="ghost" size="icon" className="text-white hover:bg-white/10" onClick={() => setOpen(false)}><X /></Button></div>
            {sidebar}
          </aside>
        </div>
      )}
      <div className="md:pl-60">
        <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b bg-background/75 px-4 backdrop-blur-xl md:px-8">
          <Button variant="ghost" size="icon" className="md:hidden" onClick={() => setOpen(true)} aria-label="Mở menu"><Menu /></Button>
          {user!.role !== "admin" && <QuickSearch />}
          <div className="ml-auto flex items-center gap-2">
            <NotificationBell />
            <AccountMenu />
          </div>
        </header>
        <main key={pathname} className={cn("mx-auto grid max-w-6xl gap-6 px-4 py-6 animate-in fade-in slide-in-from-bottom-1 duration-300 md:px-8", user!.role === "candidate" && "pb-24")}>
          <ErrorBoundary><Suspense fallback={<Loading />}><Outlet /></Suspense></ErrorBoundary>
        </main>
      </div>
      {user!.role === "candidate" && <ChatWidget />}
    </div>
  )
}

// Ô tìm việc nhanh trên thanh đầu trang (ứng viên, nhà tuyển dụng)
function QuickSearch() {
  const nav = useNavigate()
  const [q, setQ] = useState("")
  const submit = (e: FormEvent) => { e.preventDefault(); nav(`/jobs?q=${encodeURIComponent(q.trim())}`); setQ("") }
  return (
    <form onSubmit={submit} className="hidden w-full max-w-sm items-center gap-2 rounded-full border bg-card px-3.5 py-1.5 text-sm shadow-xs transition-colors focus-within:border-primary/50 focus-within:ring-3 focus-within:ring-primary/10 sm:flex">
      <Search className="size-4 text-muted-foreground" />
      <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Tìm việc làm, kỹ năng…" aria-label="Tìm việc làm"
        className="w-full bg-transparent outline-none placeholder:text-muted-foreground" />
    </form>
  )
}

function AccountMenu() {
  const { user, logout } = useAuth()
  const nav = useNavigate()
  const initials = user!.full_name.split(/\s+/).slice(-1)[0]?.[0]?.toUpperCase() ?? "?"
  return (
    <DropdownMenu>
      <DropdownMenuTrigger className="flex items-center gap-2 rounded-lg px-2 py-1.5 text-left hover:bg-muted">
        <span className="grid size-8 place-items-center rounded-full bg-gradient-to-br from-primary to-violet-500 text-sm font-semibold text-white ring-2 ring-background shadow-sm">{initials}</span>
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
  if ((n.type === "interview_reminder" || n.type === "offer_expired") && n.data.for === "recruiter") return `/recruiter/applications/${n.data.application_id}`
  if (n.type === "interview_response") return `/recruiter/applications/${n.data.application_id}`
  const mine = n.data.application_id ? `/applications?focus=${n.data.application_id}` : "/applications"  // cuộn tới đúng hồ sơ
  if (n.type === "offer_sent" || n.type === "offer_expired") return mine
  if (n.type === "application_status" || n.type.startsWith("interview")) return mine
  if (n.type === "offer_response") return `/recruiter/applications/${n.data.application_id}`
  if (n.type === "job_closed") return "/recruiter/jobs"
  if (n.type === "job_match" || n.type === "job_invite") return `/jobs/${n.data.job_id}`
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
