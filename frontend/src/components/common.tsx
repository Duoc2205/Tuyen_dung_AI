// Thành phần dùng chung giữa các trang: tiêu đề trang, thẻ số liệu, trạng thái trống, vòng điểm, thẻ tin tuyển dụng.
import type { LucideIcon } from "lucide-react"
import {
  BriefcaseBusiness, Building2, Clock, Factory, GraduationCap, HeartPulse, Inbox, Landmark, Languages, Leaf, LoaderCircle, MapPin,
  Megaphone, Monitor, Palette, Scale, Shapes, ShoppingBag, Truck, UtensilsCrossed, Wallet, Zap,
} from "lucide-react"
import { useState, type ReactNode } from "react"
import { Link } from "react-router-dom"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import type { Job } from "@/lib/api"
import { cn } from "@/lib/utils"
import { EDU_LABEL, STATUS_LABEL, STATUS_STYLE, categoryName, months, salary, timeAgo, titleCase } from "@/lib/labels"

export function PageHeader({ title, description, actions }: { title: string; description?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div className="grid gap-1">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="text-sm text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  )
}

export function StatCard({ icon: Icon, label, value, hint, tone = "blue" }:
  { icon: LucideIcon; label: string; value: ReactNode; hint?: ReactNode; tone?: "blue" | "green" | "violet" | "amber" }) {
  const tones = {
    blue: "bg-blue-50 text-blue-600", green: "bg-emerald-50 text-emerald-600",
    violet: "bg-violet-50 text-violet-600", amber: "bg-amber-50 text-amber-600",
  }
  return (
    <Card>
      <CardContent className="flex items-center gap-4">
        <div className={cn("grid size-11 shrink-0 place-items-center rounded-xl", tones[tone])}><Icon className="size-5" /></div>
        <div className="grid min-w-0">
          <span className="text-sm text-muted-foreground">{label}</span>
          <span className="text-2xl font-semibold tabular-nums">{value}</span>
          {hint && <span className="truncate text-xs text-muted-foreground">{hint}</span>}
        </div>
      </CardContent>
    </Card>
  )
}

export function EmptyState({ icon: Icon = Inbox, title, description, action }:
  { icon?: LucideIcon; title: string; description?: ReactNode; action?: ReactNode }) {
  return (
    <div className="grid justify-items-center gap-2 rounded-xl border border-dashed bg-background px-6 py-12 text-center">
      <div className="grid size-12 place-items-center rounded-full bg-muted"><Icon className="size-6 text-muted-foreground" /></div>
      <p className="font-medium">{title}</p>
      {description && <p className="max-w-md text-sm text-muted-foreground">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  )
}

export function Loading({ label = "Đang tải…" }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-10 text-sm text-muted-foreground">
      <LoaderCircle className="size-4 animate-spin" /> {label}
    </div>
  )
}

/** Vòng tròn mức phù hợp 0–1 (màu theo ngưỡng). */
export function ScoreRing({ value, size = 56, stroke = 6 }: { value: number | null | undefined; size?: number; stroke?: number }) {
  const v = Math.max(0, Math.min(1, value ?? 0))
  const r = (size - stroke) / 2
  const c = 2 * Math.PI * r
  const color = v >= 0.7 ? "var(--color-success)" : v >= 0.45 ? "var(--color-primary)" : "var(--color-warning)"
  return (
    <div className="relative grid shrink-0 place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--color-muted)" strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={stroke} strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - v)} />
      </svg>
      <span className="absolute text-sm font-semibold tabular-nums" style={{ fontSize: size / 4.2 }}>{Math.round(v * 100)}%</span>
    </div>
  )
}

export function StatusBadge({ status }: { status: string }) {
  return <span className={cn("inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium", STATUS_STYLE[status])}>
    {STATUS_LABEL[status] ?? status}
  </span>
}

export function CompanyLogo({ name, className }: { name: string | null; className?: string }) {
  const initials = (name ?? "?").split(/\s+/).filter(Boolean).slice(-2).map((w) => w[0]).join("").toUpperCase()
  return (
    <div className={cn("grid size-12 shrink-0 place-items-center rounded-lg border bg-gradient-to-br from-blue-50 to-indigo-50 font-semibold text-blue-700", className)}>
      {name ? initials : <Building2 className="size-5" />}
    </div>
  )
}

export function JobMeta({ job, className }: { job: Job; className?: string }) {
  return (
    <div className={cn("flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted-foreground", className)}>
      <span className="inline-flex items-center gap-1 font-medium text-emerald-700"><Wallet className="size-3.5" />{salary(job.salary_min, job.salary_max)}</span>
      <span className="inline-flex items-center gap-1"><MapPin className="size-3.5" />{job.location ? titleCase(job.location) : "Không ghi"}</span>
      <span className="inline-flex items-center gap-1"><GraduationCap className="size-3.5" />{EDU_LABEL[job.edu_min] ?? "—"}</span>
      <span className="inline-flex items-center gap-1"><Clock className="size-3.5" />{job.exp_months ? months(job.exp_months) : "Không yêu cầu KN"}</span>
    </div>
  )
}

export function JobCard({ job, action, extra }: { job: Job; action?: ReactNode; extra?: ReactNode }) {
  return (
    <Card className="transition-shadow hover:shadow-md">
      <CardContent className="flex gap-4">
        {job.company_name ? <CompanyLogo name={job.company_name} /> : (() => {
          const Icon = categoryIcon(job.category)
          return <div className="grid size-12 shrink-0 place-items-center rounded-lg border bg-gradient-to-br from-blue-50 to-indigo-50 text-blue-700"><Icon className="size-5" /></div>
        })()}
        <div className="grid min-w-0 flex-1 gap-1.5">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <Link to={`/jobs/${job.id}`} className="line-clamp-1 font-semibold hover:text-primary">{job.title}</Link>
              <p className="line-clamp-1 text-sm text-muted-foreground">{job.company_name ?? "Nhà tuyển dụng trên VietJobs"}</p>
            </div>
            {action}
          </div>
          <JobMeta job={job} />
          <div className="flex flex-wrap items-center gap-1.5 pt-1">
            <Badge variant="outline" className="font-normal">{categoryName(job.category)}</Badge>
            {job.skills.slice(0, 5).map((s) => <Badge key={s} variant="secondary" className="font-normal">{s}</Badge>)}
            <span className="ml-auto text-xs text-muted-foreground">{timeAgo(job.created_at)}</span>
          </div>
          {extra}
        </div>
      </CardContent>
    </Card>
  )
}

// Hộp xác nhận cho thao tác không hoàn tác được (xóa CV, rút hồ sơ, xóa tài khoản...)
export function ConfirmButton({ trigger, title, description, confirmLabel = "Xác nhận", onConfirm, busy, children }: {
  trigger: ReactNode; title: string; description: ReactNode; confirmLabel?: string
  onConfirm: () => void; busy?: boolean; children?: ReactNode
}) {
  const [open, setOpen] = useState(false)
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <span onClick={() => setOpen(true)} className="contents">{trigger}</span>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>
        <form className="grid gap-4" onSubmit={(e) => { e.preventDefault(); onConfirm() }}>
          {children}
          <DialogFooter>
            <Button variant="outline" onClick={() => setOpen(false)}>Hủy</Button>
            <Button type="submit" variant="destructive" disabled={busy}>{busy ? "Đang xử lý…" : confirmLabel}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

// biểu tượng cho 16 nhóm ngành (slug theo VietJobs); nhóm mới do quản trị thêm dùng biểu tượng chung
const CAT_ICON: Record<string, LucideIcon> = {
  "công_nghệ_thông_tin_kỹ_thuật_số": Monitor,
  "du_lịch_nhà_hàng_khách_sạn_dịch_vụ": UtensilsCrossed,
  "giáo_dục_đào_tạo_nghiên_cứu": GraduationCap,
  "kinh_doanh_bán_hàng_chăm_sóc_khách_hàng": ShoppingBag,
  "kỹ_thuật_điện_điện_tử_viễn_thông": Zap,
  "logistics_vận_tải_chuỗi_cung_ứng": Truck,
  "marketing_truyền_thông_quảng_cáo_nội_dung": Megaphone,
  "ngôn_ngữ_dịch_thuật": Languages,
  "nhân_sự_hành_chính_pháp_chế_tư_vấn": Scale,
  "nhóm_nghề_khác": Shapes,
  "nông_nghiệp_năng_lượng_môi_trường": Leaf,
  "sản_xuất_lao_động_phổ_thông_cơ_khí": Factory,
  "tài_chính_kế_toán_ngân_hàng_bảo_hiểm": Landmark,
  "thiết_kế_nghệ_thuật_giải_trí_truyền_hình_báo_chí": Palette,
  "xây_dựng_kiến_trúc_bất_động_sản": Building2,
  "y_tế_dược_chăm_sóc_sức_khỏe_công_nghệ_sinh_học": HeartPulse,
}
export const categoryIcon = (slug: string | null | undefined): LucideIcon => CAT_ICON[slug ?? ""] ?? BriefcaseBusiness
