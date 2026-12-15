import { useState, type FormEvent } from "react"
import { CheckCircle2, Sparkles } from "lucide-react"
import type { ReactNode } from "react"
import { Link, useNavigate, useSearchParams } from "react-router-dom"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { api, type Role } from "@/lib/api"
import { useAuth } from "@/lib/auth"

export const HOME: Record<Role, string> = { candidate: "/candidate", recruiter: "/recruiter", admin: "/admin" }

const POINTS = [
  "CV được ẩn danh trước khi AI xử lý",
  "Mỗi thông tin trích xuất kèm câu trích dẫn từ CV",
  "Gợi ý và xếp hạng có giải thích rõ ràng",
  "Trợ lý AI giải đáp về CV và việc làm được gợi ý",
]

// Khung trang xác thực: bên trái giới thiệu, bên phải biểu mẫu
function AuthFrame({ title, description, children }: { title: string; description: string; children: ReactNode }) {
  return (
    <div className="mx-auto grid min-h-[calc(100vh-4rem)] max-w-6xl items-center gap-10 px-4 py-10 md:grid-cols-2">
      <div className="hidden gap-6 md:grid">
        <span className="grid size-12 place-items-center rounded-xl bg-primary text-primary-foreground"><Sparkles /></span>
        <h2 className="text-3xl font-bold tracking-tight">Hệ thống tuyển dụng thông minh ứng dụng AI</h2>
        <ul className="grid gap-3">
          {POINTS.map((p) => (
            <li key={p} className="flex items-center gap-3 text-muted-foreground"><CheckCircle2 className="size-5 text-success" />{p}</li>
          ))}
        </ul>
      </div>
      <Card className="w-full max-w-md justify-self-center shadow-lg">
        <CardHeader>
          <CardTitle className="text-xl">{title}</CardTitle>
          <CardDescription>{description}</CardDescription>
        </CardHeader>
        <CardContent>{children}</CardContent>
      </Card>
    </div>
  )
}

function Field({ id, label, ...p }: { id: string; label: string } & React.ComponentProps<typeof Input>) {
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      <Input id={id} name={id} required {...p} />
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
          <Field id="email" label="Email" type="email" autoComplete="email" />
          <Field id="password" label="Mật khẩu" type="password" autoComplete="current-password" />
          <Button type="submit" disabled={busy}>{busy ? "Đang đăng nhập…" : "Đăng nhập"}</Button>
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
          <div className="grid grid-cols-2 gap-2">
            {(["candidate", "recruiter"] as Role[]).map((r) => (
              <Button key={r} type="button" variant={role === r ? "default" : "outline"} onClick={() => setRole(r)}>
                {r === "candidate" ? "Tôi tìm việc" : "Tôi tuyển dụng"}
              </Button>
            ))}
          </div>
          <Field id="full_name" label="Họ tên" autoComplete="name" />
          {role === "recruiter" && <Field id="company_name" label="Tên công ty" />}
          <Field id="email" label="Email" type="email" autoComplete="email" />
          <Field id="password" label="Mật khẩu (tối thiểu 8 ký tự)" type="password" minLength={8} autoComplete="new-password" />
          <label className="flex items-start gap-2 text-sm text-muted-foreground">
            <input type="checkbox" name="consent" required className="mt-0.5 size-4 shrink-0 accent-primary" />
            <span>
              Tôi đồng ý để hệ thống xử lý dữ liệu cá nhân {role === "candidate" ? "trong CV (được ẩn danh trước khi phân tích bằng AI) " : ""}
              theo <Link to="/privacy" target="_blank" className="font-medium text-primary hover:underline">Chính sách dữ liệu</Link>.
            </span>
          </label>
          <Button type="submit" disabled={busy}>{busy ? "Đang tạo…" : "Đăng ký"}</Button>
          <p className="text-center text-sm text-muted-foreground">
            Đã có tài khoản? <Link className="font-medium text-primary hover:underline" to="/login">Đăng nhập</Link>
          </p>
        </form>
    </AuthFrame>
  )
}
