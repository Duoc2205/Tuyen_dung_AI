// Thành phần dùng chung giữa các trang: tiêu đề trang, thẻ số liệu, trạng thái trống, vòng điểm, thẻ tin tuyển dụng.
import type { LucideIcon } from "lucide-react"
import {
  BriefcaseBusiness, Building2, Clock, ExternalLink, Factory, GraduationCap, HeartPulse, Inbox, Landmark, Languages, Leaf, LoaderCircle, MapPin,
  Megaphone, Monitor, Palette, Scale, Shapes, ShoppingBag, Truck, UtensilsCrossed, Wallet, Zap,
} from "lucide-react"
import { useEffect, useState, type ReactNode } from "react"
import { Link } from "react-router-dom"

import { Badge } from "@/components/ui/badge"
import { Button, buttonVariants } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import type { Job } from "@/lib/api"
import { cn } from "@/lib/utils"
import { EDU_LABEL, SOURCE_LABEL, STATUS_LABEL, STATUS_STYLE, WORK_TYPE_LABEL, categoryName, months, salary, timeAgo, titleCase } from "@/lib/labels"

// nhóm nút chọn dạng "viên thuốc" có số đếm (lọc nhanh)
export function Chips<T extends string>({ value, onChange, items }: { value: T; onChange: (v: T) => void; items: { key: T; label: ReactNode; count?: number }[] }) {
  return (
    <div className="flex flex-wrap gap-2">
      {items.map((it) => (
        <button key={it.key} type="button" onClick={() => onChange(it.key)}
          className={cn("flex items-center gap-2 rounded-full border px-3 py-1 text-sm transition-colors",
            value === it.key ? "border-primary bg-primary text-primary-foreground" : "bg-background hover:border-primary/50")}>
          {it.label}
          {it.count != null && <span className={cn("rounded-full px-1.5 text-xs tabular-nums", value === it.key ? "bg-white/20" : "bg-muted")}>{it.count.toLocaleString("vi-VN")}</span>}
        </button>
      ))}
    </div>
  )
}

// tiêu đề tab trình duyệt theo trang (lịch sử duyệt, nhiều tab mở cùng lúc dễ phân biệt)
export function useTitle(title?: string | null) {
  useEffect(() => {
    if (!title) return
    const prev = document.title
    document.title = `${title} · Tuyển dụng AI`
    return () => { document.title = prev }
  }, [title])
}

export function PageHeader({ title, description, actions, icon: Icon }:
  { title: string; description?: ReactNode; actions?: ReactNode; icon?: LucideIcon }) {
  useTitle(title)
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div className="flex min-w-0 items-start gap-3.5">
        {Icon && (
          <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-primary to-violet-500 text-white shadow-lg shadow-primary/25">
            <Icon className="size-5" />
          </span>
        )}
        <div className="grid min-w-0 gap-1">
          <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
          {description && <p className="text-sm text-muted-foreground">{description}</p>}
        </div>
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  )
}

const STAT_TONE = {
  blue: "from-primary to-violet-500 shadow-primary/25", green: "from-emerald-500 to-teal-500 shadow-emerald-500/25",
  violet: "from-violet-500 to-fuchsia-500 shadow-violet-500/25", amber: "from-amber-400 to-orange-500 shadow-amber-500/25",
}

export function StatCard({ icon: Icon, label, value, hint, tone = "blue" }:
  { icon: LucideIcon; label: string; value: ReactNode; hint?: ReactNode; tone?: keyof typeof STAT_TONE }) {
  return (
    <Card className="relative lift">
      <div className={cn("pointer-events-none absolute -top-12 -right-12 size-32 rounded-full bg-gradient-to-br opacity-10", STAT_TONE[tone])} aria-hidden />
      <CardContent className="flex items-center gap-4">
        <div className={cn("grid size-11 shrink-0 place-items-center rounded-xl bg-gradient-to-br text-white shadow-lg", STAT_TONE[tone])}><Icon className="size-5" /></div>
        <div className="grid min-w-0">
          <span className="text-sm text-muted-foreground">{label}</span>
          <span className="font-heading text-2xl font-bold tabular-nums">{value}</span>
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

const LOGO_TONES = [
  "from-indigo-50 to-violet-100 text-indigo-700", "from-sky-50 to-cyan-100 text-sky-700", "from-emerald-50 to-teal-100 text-emerald-700",
  "from-amber-50 to-orange-100 text-orange-700", "from-rose-50 to-pink-100 text-rose-700", "from-fuchsia-50 to-purple-100 text-fuchsia-700",
]

export function CompanyLogo({ name, className }: { name: string | null; className?: string }) {
  const initials = (name ?? "?").split(/\s+/).map((w) => w.replace(/[^\p{L}\p{N}]/gu, "")).filter(Boolean).slice(-2).map((w) => w[0]).join("").toUpperCase()
  const tone = LOGO_TONES[[...(name ?? "")].reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) % 997, 0) % LOGO_TONES.length]
  return (
    <div className={cn("grid size-12 shrink-0 place-items-center rounded-xl border border-black/5 bg-gradient-to-br font-heading font-semibold", tone, className)}>
      {name ? initials : <Building2 className="size-5" />}
    </div>
  )
}

/** Ô biểu tượng nhóm ngành, mỗi nhóm một màu (dễ phân biệt khi lướt danh sách). */
export function CategoryTile({ slug, className }: { slug: string | null | undefined; className?: string }) {
  const Icon = categoryIcon(slug)
  return (
    <div className={cn("grid size-12 shrink-0 place-items-center rounded-xl ring-1 ring-inset", categoryTone(slug), className)}>
      <Icon className="size-5" />
    </div>
  )
}

export function JobMeta({ job, className }: { job: Job; className?: string }) {
  return (
    <div className={cn("flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted-foreground", className)}>
      <span className="inline-flex items-center gap-1 font-medium text-emerald-700"><Wallet className="size-3.5" />{job.pay_text ?? salary(job.salary_min, job.salary_max)}</span>
      <span className="inline-flex items-center gap-1"><MapPin className="size-3.5" />{job.location ? titleCase(job.location) : "Không ghi"}</span>
      <span className="inline-flex items-center gap-1"><GraduationCap className="size-3.5" />{EDU_LABEL[job.edu_min] ?? "—"}</span>
      <span className="inline-flex items-center gap-1"><Clock className="size-3.5" />{job.exp_months ? months(job.exp_months) : "Không yêu cầu KN"}</span>
    </div>
  )
}

export function employerName(job: Job) {
  return job.company_name ?? (job.external_url ? `Đăng trên ${SOURCE_LABEL[job.source] ?? job.source}` : "Nhà tuyển dụng trên VietJobs")
}

// nhãn nhóm ngành › lĩnh vực con, hình thức làm việc (khác toàn thời gian) và nguồn (tin từ trang việc làm khác)
export function JobTags({ job }: { job: Job }) {
  return (
    <>
      <Badge variant="outline" className="font-normal">
        {categoryName(job.category)}{job.subcategory && job.subcategory !== "khac" && job.subcategory_name ? ` › ${job.subcategory_name}` : ""}
      </Badge>
      {job.work_type && job.work_type !== "full_time" && <Badge className="bg-amber-50 font-normal text-amber-800">{WORK_TYPE_LABEL[job.work_type]}</Badge>}
      {job.external_url && (
        <Badge className="gap-1 bg-violet-50 font-normal text-violet-800" title="Tin lấy từ trang việc làm khác qua API công khai — ứng tuyển trên trang gốc">
          <ExternalLink className="size-3" />{SOURCE_LABEL[job.source] ?? job.source}
        </Badge>
      )}
    </>
  )
}

// nút ứng tuyển ở trang gốc cho tin nguồn ngoài (điều kiện sử dụng của nguồn: nút ứng tuyển dẫn về tin gốc)
export function ExternalApply({ job, size = "sm" }: { job: Job; size?: "sm" | "lg" }) {
  return (
    <a href={job.external_url!} target="_blank" rel="noopener noreferrer"
      className={cn(buttonVariants({ size }), "shrink-0")}>
      Ứng tuyển trên {SOURCE_LABEL[job.source] ?? job.source}<ExternalLink className="size-3.5" />
    </a>
  )
}

export function JobCard({ job, action, extra }: { job: Job; action?: ReactNode; extra?: ReactNode }) {
  return (
    <Card className="lift hover:ring-primary/25">
      <CardContent className="flex gap-4">
        {job.company_name ? <CompanyLogo name={job.company_name} /> : <CategoryTile slug={job.category} />}
        <div className="grid min-w-0 flex-1 gap-1.5">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <Link to={`/jobs/${job.id}`} className="line-clamp-1 font-semibold hover:text-primary">{job.title}</Link>
              <p className="line-clamp-1 text-sm text-muted-foreground">{employerName(job)}</p>
            </div>
            {action}
          </div>
          <JobMeta job={job} />
          <div className="flex flex-wrap items-center gap-1.5 pt-1">
            <JobTags job={job} />
            {job.skills.slice(0, 4).map((s) => <Badge key={s} variant="secondary" className="font-normal">{s}</Badge>)}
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

// màu nền + chữ + viền cho từng nhóm ngành (chuỗi đầy đủ để Tailwind nhận ra)
const CAT_TONE: Record<string, string> = {
  "công_nghệ_thông_tin_kỹ_thuật_số": "bg-sky-50 text-sky-700 ring-sky-200/70",
  "du_lịch_nhà_hàng_khách_sạn_dịch_vụ": "bg-orange-50 text-orange-700 ring-orange-200/70",
  "giáo_dục_đào_tạo_nghiên_cứu": "bg-violet-50 text-violet-700 ring-violet-200/70",
  "kinh_doanh_bán_hàng_chăm_sóc_khách_hàng": "bg-rose-50 text-rose-700 ring-rose-200/70",
  "kỹ_thuật_điện_điện_tử_viễn_thông": "bg-amber-50 text-amber-700 ring-amber-200/70",
  "logistics_vận_tải_chuỗi_cung_ứng": "bg-teal-50 text-teal-700 ring-teal-200/70",
  "marketing_truyền_thông_quảng_cáo_nội_dung": "bg-fuchsia-50 text-fuchsia-700 ring-fuchsia-200/70",
  "ngôn_ngữ_dịch_thuật": "bg-cyan-50 text-cyan-700 ring-cyan-200/70",
  "nhân_sự_hành_chính_pháp_chế_tư_vấn": "bg-indigo-50 text-indigo-700 ring-indigo-200/70",
  "nhóm_nghề_khác": "bg-slate-100 text-slate-700 ring-slate-200/70",
  "nông_nghiệp_năng_lượng_môi_trường": "bg-lime-50 text-lime-700 ring-lime-200/70",
  "sản_xuất_lao_động_phổ_thông_cơ_khí": "bg-stone-100 text-stone-700 ring-stone-200/70",
  "tài_chính_kế_toán_ngân_hàng_bảo_hiểm": "bg-emerald-50 text-emerald-700 ring-emerald-200/70",
  "thiết_kế_nghệ_thuật_giải_trí_truyền_hình_báo_chí": "bg-pink-50 text-pink-700 ring-pink-200/70",
  "xây_dựng_kiến_trúc_bất_động_sản": "bg-yellow-50 text-yellow-800 ring-yellow-200/70",
  "y_tế_dược_chăm_sóc_sức_khỏe_công_nghệ_sinh_học": "bg-red-50 text-red-700 ring-red-200/70",
}
export const categoryTone = (slug: string | null | undefined) => CAT_TONE[slug ?? ""] ?? "bg-accent text-accent-foreground ring-primary/15"
