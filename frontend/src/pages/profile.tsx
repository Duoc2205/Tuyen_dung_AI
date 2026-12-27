// Hồ sơ cá nhân: sửa họ tên (nhà tuyển dụng sửa thêm thông tin công ty), đổi mật khẩu.
import { useMutation, useQuery } from "@tanstack/react-query"
import { CalendarDays, Download, KeyRound, Mail, ShieldCheck, Trash2, UserRound } from "lucide-react"
import { useState, type FormEvent } from "react"
import { Link } from "react-router-dom"
import { toast } from "sonner"

import { ConfirmButton } from "@/components/common"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { api } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { ROLE_LABEL } from "@/lib/labels"

export function ProfilePage() {
  const { user, refresh } = useAuth()
  const isRec = user?.role === "recruiter"
  const company = useQuery({ queryKey: ["company"], queryFn: api.company, enabled: isRec })
  const save = useMutation({
    mutationFn: api.updateProfile,
    onSuccess: async () => { await refresh(); toast.success("Đã lưu hồ sơ") },
    onError: (e) => toast.error(e.message),
  })
  const pw = useMutation({
    mutationFn: ({ o, n }: { o: string; n: string }) => api.changePassword(o, n),
    onSuccess: () => toast.success("Đã đổi mật khẩu · các phiên đăng nhập trên thiết bị khác đã bị đăng xuất"),
    onError: (e) => toast.error(e.message),
  })
  const submitProfile = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
    save.mutate({
      full_name: f.full_name,
      ...(isRec ? { company_name: f.company_name, company_description: f.company_description } : {}),
      ...(user?.role === "candidate" ? { job_alerts: f.job_alerts === "on", discoverable: f.discoverable === "on", phone: f.phone ?? "" } : {}),
    })
  }
  const submitPw = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const form = e.currentTarget
    const f = Object.fromEntries(new FormData(form)) as Record<string, string>
    if (f.new_password !== f.confirm) return toast.error("Mật khẩu nhập lại không khớp")
    pw.mutate({ o: f.old_password, n: f.new_password }, { onSuccess: () => form.reset() })
  }
  if (!user) return null
  return (
    <>
      <section className="relative overflow-hidden rounded-2xl bg-hero p-6 md:p-8">
        <div className="absolute -top-20 -right-16 size-64 rounded-full bg-white/10" aria-hidden />
        <div className="relative flex flex-wrap items-center gap-5">
          <span className="grid size-16 shrink-0 place-items-center rounded-full bg-white/20 text-2xl font-bold ring-4 ring-white/25">
            {(user.full_name.trim().split(/\s+/).pop()?.[0] ?? "?").toUpperCase()}
          </span>
          <div className="grid min-w-0 gap-1">
            <span className="text-sm text-white/75">Hồ sơ cá nhân</span>
            <h1 className="truncate text-2xl font-bold tracking-tight">{user.full_name}</h1>
            <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-white/85">
              <span className="inline-flex items-center gap-1"><Mail className="size-3.5" />{user.email}</span>
              <span className="rounded-full bg-white/15 px-2 py-0.5 text-xs">{ROLE_LABEL[user.role]}</span>
              <span className="inline-flex items-center gap-1"><CalendarDays className="size-3.5" />Tham gia {new Date(user.created_at).toLocaleDateString("vi-VN")}</span>
            </p>
          </div>
        </div>
      </section>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle className="flex items-center gap-2"><UserRound className="size-4" />Thông tin {isRec ? "tài khoản & công ty" : "tài khoản"}</CardTitle></CardHeader>
          <CardContent>
            {/* key: dựng lại biểu mẫu khi dữ liệu công ty tải xong để giá trị mặc định đúng */}
            <form key={company.data?.id ?? "u"} onSubmit={submitProfile} className="grid gap-3">
              <div className="grid gap-1.5"><Label htmlFor="full_name">Họ tên</Label><Input id="full_name" name="full_name" required defaultValue={user.full_name} /></div>
              {isRec && (
                <>
                  <div className="grid gap-1.5"><Label htmlFor="company_name">Tên công ty</Label>
                    <Input id="company_name" name="company_name" required defaultValue={company.data?.name ?? ""} /></div>
                  <div className="grid gap-1.5"><Label htmlFor="company_description">Giới thiệu công ty</Label>
                    <Textarea id="company_description" name="company_description" rows={4} defaultValue={company.data?.description ?? ""} /></div>
                </>
              )}
              {user.role === "candidate" && (
                <div className="grid gap-1.5">
                  <Label htmlFor="phone">Số điện thoại liên hệ <span className="font-normal text-muted-foreground">(không bắt buộc)</span></Label>
                  <Input id="phone" name="phone" type="tel" inputMode="tel" maxLength={20} pattern="(\+?[0-9][0-9 .\-]{7,18})?"
                    title="8–19 chữ số, có thể bắt đầu bằng +" placeholder="vd: 0912 345 678" defaultValue={user.phone ?? ""} />
                  <span className="text-xs text-muted-foreground">Giống email: nhà tuyển dụng chỉ thấy khi đã mời bạn phỏng vấn. Không đưa vào CV hay gửi cho AI.</span>
                </div>
              )}
              {user.role === "candidate" && (
                <label className="flex items-start gap-2 text-sm">
                  <input type="checkbox" name="job_alerts" defaultChecked={user.job_alerts ?? true} className="mt-0.5 size-4 shrink-0 accent-primary" />
                  <span>Báo cho tôi khi có tin tuyển dụng mới phù hợp với CV
                    <span className="block text-xs text-muted-foreground">Mức phù hợp do thuật toán so khớp tính trên CV đã ẩn danh.</span></span>
                </label>
              )}
              {user.role === "candidate" && (
                <label className="flex items-start gap-2 text-sm">
                  <input type="checkbox" name="discoverable" defaultChecked={user.discoverable ?? false} className="mt-0.5 size-4 shrink-0 accent-primary" />
                  <span>Cho phép nhà tuyển dụng tìm thấy hồ sơ của tôi và mời ứng tuyển
                    <span className="block text-xs text-muted-foreground">Nhà tuyển dụng chỉ thấy bản ẩn danh (kỹ năng, kinh nghiệm, học vấn, mức phù hợp) —
                      không thấy họ tên, email, SĐT hay nội dung CV. Bạn tự quyết định có nộp hồ sơ hay không; tắt lúc nào cũng được.</span></span>
                </label>
              )}
              <Button type="submit" className="w-fit" disabled={save.isPending}>Lưu thay đổi</Button>
            </form>
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle className="flex items-center gap-2"><KeyRound className="size-4" />Đổi mật khẩu</CardTitle>
            <CardDescription>Mật khẩu mới tối thiểu 8 ký tự</CardDescription></CardHeader>
          <CardContent>
            <form onSubmit={submitPw} className="grid gap-3">
              <div className="grid gap-1.5"><Label htmlFor="old_password">Mật khẩu hiện tại</Label>
                <Input id="old_password" name="old_password" type="password" required autoComplete="current-password" /></div>
              <div className="grid gap-1.5"><Label htmlFor="new_password">Mật khẩu mới</Label>
                <Input id="new_password" name="new_password" type="password" required minLength={8} autoComplete="new-password" /></div>
              <div className="grid gap-1.5"><Label htmlFor="confirm">Nhập lại mật khẩu mới</Label>
                <Input id="confirm" name="confirm" type="password" required minLength={8} autoComplete="new-password" /></div>
              <Button type="submit" className="w-fit" disabled={pw.isPending}>Đổi mật khẩu</Button>
            </form>
          </CardContent>
        </Card>
        <PrivacyCard />
      </div>
    </>
  )
}

// Quyền của chủ thể dữ liệu (NĐ 13/2023/NĐ-CP): tải về dữ liệu của mình, xóa tài khoản
function PrivacyCard() {
  const { user, logout } = useAuth()
  const [pwd, setPwd] = useState("")
  const isCand = user?.role === "candidate"
  const del = useMutation({
    mutationFn: () => api.deleteAccount(pwd),
    // tải lại hẳn trang chủ: nếu chỉ điều hướng, Guard của /profile sẽ chuyển sang /login ngay khi user = null
    onSuccess: () => { logout(); window.location.assign("/") },
    onError: (e) => toast.error(e.message),
  })
  return (
    <Card className="lg:col-span-2">
      <CardHeader><CardTitle className="flex items-center gap-2"><ShieldCheck className="size-4" />Dữ liệu cá nhân</CardTitle>
        <CardDescription>
          Theo <Link to="/privacy" className="text-primary hover:underline">Chính sách dữ liệu</Link>, bạn có quyền xem, tải về và xóa dữ liệu của mình.
          {user?.consent_at && <> Bạn đã đồng ý xử lý dữ liệu ngày {new Date(user.consent_at).toLocaleDateString("vi-VN")}.</>}
        </CardDescription></CardHeader>
      <CardContent className="flex flex-wrap gap-2">
        <Button variant="outline" onClick={() => api.exportMyData().catch((e) => toast.error(e.message))}><Download />Tải dữ liệu của tôi (JSON)</Button>
        {isCand ? (
          <ConfirmButton title="Xóa tài khoản vĩnh viễn?" confirmLabel="Xóa tài khoản" busy={del.isPending} onConfirm={() => del.mutate()}
            description="Toàn bộ CV (cả file gốc), hồ sơ ứng tuyển, hội thoại với trợ lý và thông báo sẽ bị xóa, không khôi phục được. Nhập mật khẩu để xác nhận."
            trigger={<Button variant="ghost" className="text-destructive hover:text-destructive"><Trash2 />Xóa tài khoản</Button>}>
            <div className="grid gap-1.5"><Label htmlFor="del_password">Mật khẩu</Label>
              <Input id="del_password" type="password" required autoComplete="current-password" value={pwd} onChange={(e) => setPwd(e.target.value)} /></div>
          </ConfirmButton>
        ) : (
          <p className="self-center text-sm text-muted-foreground">Muốn xóa tài khoản {ROLE_LABEL[user?.role ?? "recruiter"].toLowerCase()}, vui lòng liên hệ quản trị viên.</p>
        )}
      </CardContent>
    </Card>
  )
}
