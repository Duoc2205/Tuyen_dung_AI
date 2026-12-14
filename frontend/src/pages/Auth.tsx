import { useState, type FormEvent } from "react"
import { Link, useNavigate } from "react-router-dom"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { api, type Role } from "@/lib/api"
import { useAuth } from "@/lib/auth"

export const HOME: Record<Role, string> = { candidate: "/cvs", recruiter: "/recruiter/jobs", admin: "/admin" }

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
    <Card className="mx-auto mt-10 max-w-sm">
      <CardHeader>
        <CardTitle>Đăng nhập</CardTitle>
        <CardDescription>Ứng viên, nhà tuyển dụng hoặc quản trị viên</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="grid gap-4">
          <Field id="email" label="Email" type="email" autoComplete="email" />
          <Field id="password" label="Mật khẩu" type="password" autoComplete="current-password" />
          <Button type="submit" disabled={busy}>{busy ? "Đang đăng nhập…" : "Đăng nhập"}</Button>
          <p className="text-center text-sm text-muted-foreground">
            Chưa có tài khoản? <Link className="underline" to="/register">Đăng ký</Link>
          </p>
        </form>
      </CardContent>
    </Card>
  )
}

export function RegisterPage() {
  const { login } = useAuth()
  const nav = useNavigate()
  const [role, setRole] = useState<Role>("candidate")
  const [busy, setBusy] = useState(false)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
    setBusy(true)
    try {
      await api.register({ email: f.email, password: f.password, full_name: f.full_name, role, company_name: f.company_name })
      const u = await login(f.email, f.password)
      nav(HOME[u.role])
    } catch (err) {
      toast.error((err as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Card className="mx-auto mt-10 max-w-sm">
      <CardHeader>
        <CardTitle>Tạo tài khoản</CardTitle>
      </CardHeader>
      <CardContent>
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
          <Button type="submit" disabled={busy}>{busy ? "Đang tạo…" : "Đăng ký"}</Button>
        </form>
      </CardContent>
    </Card>
  )
}
