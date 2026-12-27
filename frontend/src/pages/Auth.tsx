import { useState, type ComponentProps, type FormEvent, type ReactNode } from "react"
import { BriefcaseBusiness, Building2, CheckCircle2, Lock, Mail, Search, Sparkles, UserRound, type LucideIcon } from "lucide-react"
import { useQuery } from "@tanstack/react-query"
import { Link, useNavigate, useSearchParams } from "react-router-dom"
import { toast } from "sonner"

import { useTitle } from "@/components/common"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { api, type Role } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { cn } from "@/lib/utils"

export const HOME: Record<Role, string> = { candidate: "/candidate", recruiter: "/recruiter", admin: "/admin" }

const POINTS = [
  "CV được ẩn danh trước khi AI xử lý",
  "Mỗi thông tin trích xuất kèm câu trích dẫn từ CV",
  "Gợi ý và xếp hạng có giải thích rõ ràng",
  "Trợ lý AI giải đáp về CV và việc làm được gợi ý",
]

// Khung trang xác thực: bên trái giới thiệu (nền màu), bên phải biểu mẫu
function AuthFrame({ title, description, children }: { title: string; description: string; children: ReactNode }) {
  const ov = useQuery({ queryKey: ["overview"], queryFn: api.overview })
  useTitle(title)
  return (
    <div className="mx-auto grid min-h-[calc(100vh-4rem)] max-w-5xl items-center px-4 py-8 md:py-12">
      <div className="grid overflow-hidden rounded-2xl border bg-background shadow-xl md:grid-cols-[1fr_1.05fr]">
        <div className="relative hidden overflow-hidden bg-hero p-10 md:grid md:content-between md:gap-10">
          <div className="absolute -right-20 -bottom-20 size-72 rounded-full bg-white/10" aria-hidden />
          <div className="absolute top-10 -left-16 size-40 rounded-full bg-white/5" aria-hidden />
          <div className="relative grid gap-6">
            <span className="grid size-12 place-items-center rounded-xl bg-white/15 ring-1 ring-white/25"><Sparkles /></span>
            <h2 className="text-3xl leading-tight font-bold tracking-tight">Hệ thống tuyển dụng thông minh ứng dụng AI</h2>
            <ul className="grid gap-3">
              {POINTS.map((p) => (
                <li key={p} className="flex items-start gap-3 text-white/90"><CheckCircle2 className="mt-0.5 size-5 shrink-0 text-emerald-300" />{p}</li>
              ))}
            </ul>
          </div>
          <div className="relative grid grid-cols-2 gap-3">
            <div className="rounded-xl bg-white/10 p-4 ring-1 ring-white/15">
              <div className="text-2xl font-bold tabular-nums">{ov.data ? ov.data.jobs_open.toLocaleString("vi-VN") : "—"}</div>
              <div className="text-sm text-white/75">việc làm đang tuyển</div>
            </div>
            <div className="rounded-xl bg-white/10 p-4 ring-1 ring-white/15">
              <div className="text-2xl font-bold tabular-nums">{ov.data?.categories ?? 16}</div>
              <div className="text-sm text-white/75">nhóm ngành</div>
            </div>
          </div>
        </div>
        <div className="grid content-center gap-6 p-6 sm:p-10">
          <div className="grid gap-1">
            <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
            <p className="text-sm text-muted-foreground">{description}</p>
          </div>
          {children}
        </div>
      </div>
    </div>
  )
}

function Field({ id, label, icon: Icon, ...p }: { id: string; label: string; icon?: LucideIcon } & ComponentProps<typeof Input>) {
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      <div className="relative">
        {Icon && <Icon className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />}
        <Input id={id} name={id} required className={cn("h-10", Icon && "pl-9")} {...p} />
      </div>
    </div>
  )
}

// độ mạnh mật khẩu: độ dài, chữ hoa/thường, chữ số, ký tự đặc biệt (chỉ gợi ý, backend kiểm tra tối thiểu 8 ký tự)
function Strength({ pw }: { pw: string }) {
  if (!pw) return null
  const score = [pw.length >= 8, /[a-z]/.test(pw) && /[A-Z]/.test(pw), /\d/.test(pw), /[^A-Za-z0-9]/.test(pw)].filter(Boolean).length
  const [label, color] = score <= 1 ? ["Yếu", "bg-rose-500"] : score === 2 ? ["Trung bình", "bg-amber-500"] : score === 3 ? ["Khá", "bg-blue-500"] : ["Mạnh", "bg-emerald-500"]
  return (
    <div className="flex items-center gap-2 text-xs text-muted-foreground">
      <div className="grid flex-1 grid-cols-4 gap-1">{[0, 1, 2, 3].map((i) => <span key={i} className={cn("h-1 rounded-full", i < score ? color : "bg-muted")} />)}</div>
      <span className="w-16 text-right">{label}</span>
    </div>
  )
}

export function LoginPage() {
  const { login } = useAuth()
  const nav = useNavigate()
  const [busy, setBusy] = useState(false)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    setBusy(true)
    try {
      const u = await login(String(f.get("email")), String(f.get("password")))
      nav(HOME[u.role])
    } catch (err) {
      toast.error((err as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <AuthFrame title="Đăng nhập" description="Dành cho ứng viên, nhà tuyển dụng và quản trị viên">
        <form onSubmit={submit} className="grid gap-4">
          <Field id="email" label="Email" type="email" autoComplete="email" icon={Mail} placeholder="ban@vidu.com" />
          <Field id="password" label="Mật khẩu" type="password" autoComplete="current-password" icon={Lock} />
          <Button type="submit" size="lg" className="h-10" disabled={busy}>{busy ? "Đang đăng nhập…" : "Đăng nhập"}</Button>
          <p className="text-center text-xs text-muted-foreground">
            Quên mật khẩu? Liên hệ quản trị viên để được cấp mật khẩu tạm, rồi đổi lại ở trang Hồ sơ cá nhân.
          </p>
          <p className="text-center text-sm text-muted-foreground">
            Chưa có tài khoản? <Link className="font-medium text-primary hover:underline" to="/register">Đăng ký</Link>
          </p>
        </form>
    </AuthFrame>
  )
}

export function RegisterPage() {
  const { login } = useAuth()
  const nav = useNavigate()
  const [params] = useSearchParams()
  const [role, setRole] = useState<Role>(params.get("role") === "recruiter" ? "recruiter" : "candidate")
  const [busy, setBusy] = useState(false)
  const [pw, setPw] = useState("")
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
    setBusy(true)
    try {
      await api.register({ email: f.email, password: f.password, full_name: f.full_name, role, company_name: f.company_name, consent: f.consent === "on" })
      const u = await login(f.email, f.password)
      nav(HOME[u.role])
    } catch (err) {
      toast.error((err as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <AuthFrame title="Tạo tài khoản" description="Miễn phí cho ứng viên và nhà tuyển dụng">
        <form onSubmit={submit} className="grid gap-4">
          <div className="grid grid-cols-2 gap-2" role="group" aria-label="Loại tài khoản">
            {(["candidate", "recruiter"] as Role[]).map((r) => {
              const [Icon, name, desc] = r === "candidate" ? [Search, "Tôi tìm việc", "Tải CV, nhận gợi ý việc làm"] : [BriefcaseBusiness, "Tôi tuyển dụng", "Đăng tin, xem ứng viên xếp hạng"]
              return (
                <button key={r} type="button" aria-pressed={role === r} onClick={() => setRole(r)}
                  className={cn("grid gap-1 rounded-xl border-2 p-3 text-left transition-colors",
                    role === r ? "border-primary bg-primary/5" : "border-border hover:border-primary/40")}>
                  <span className={cn("flex items-center gap-2 text-sm font-semibold", role === r && "text-primary")}><Icon className="size-4" />{name}</span>
                  <span className="text-xs text-muted-foreground">{desc}</span>
                </button>
              )
            })}
          </div>
          <Field id="full_name" label="Họ tên" autoComplete="name" icon={UserRound} />
          {role === "recruiter" && <Field id="company_name" label="Tên công ty" icon={Building2} />}
          <Field id="email" label="Email" type="email" autoComplete="email" icon={Mail} placeholder="ban@vidu.com" />
          <div className="grid gap-1.5">
            <Field id="password" label="Mật khẩu (tối thiểu 8 ký tự)" type="password" minLength={8} autoComplete="new-password" icon={Lock}
              value={pw} onChange={(e) => setPw(e.target.value)} />
            <Strength pw={pw} />
          </div>
          <label className="flex items-start gap-2 text-sm text-muted-foreground">
            <input type="checkbox" name="consent" required className="mt-0.5 size-4 shrink-0 accent-primary" />
            <span>
              Tôi đồng ý để hệ thống xử lý dữ liệu cá nhân {role === "candidate" ? "trong CV (được ẩn danh trước khi phân tích bằng AI) " : ""}
              theo <Link to="/privacy" target="_blank" className="font-medium text-primary hover:underline">Chính sách dữ liệu</Link>.
            </span>
          </label>
          <Button type="submit" size="lg" className="h-10" disabled={busy}>{busy ? "Đang tạo…" : "Đăng ký"}</Button>
          <p className="text-center text-sm text-muted-foreground">
            Đã có tài khoản? <Link className="font-medium text-primary hover:underline" to="/login">Đăng nhập</Link>
          </p>
        </form>
    </AuthFrame>
  )
}
