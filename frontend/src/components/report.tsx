// Các thẻ báo cáo quy trình tuyển dụng — dùng chung cho trang Báo cáo của NTD và trang Thống kê của quản trị.
// Số liệu do backend/app/services/report.py tính từ nhật ký hồ sơ; chỉ để xem lại, không đổi hồ sơ nào.
import { ArrowRight, Ban, CalendarCheck, CircleCheck, CircleX, Clock, FileSignature, Filter, Gauge, Hourglass, Scale, Send, Timer, UserSearch, UserX } from "lucide-react"
import type { ReactNode } from "react"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import type { RecruitReport } from "@/lib/api"
import { REC_LABEL, REJECT_LABEL, STATUS_BAR, STATUS_LABEL, pct } from "@/lib/labels"
import { cn } from "@/lib/utils"

export const REASON_LABEL: Record<string, string> = { ...REJECT_LABEL, declined_offer: "Ứng viên từ chối lời mời" }
const rate = (x: number | null) => (x == null ? "—" : pct(x))
export const days = (x: number | null) => (x == null ? "—" : x < 1 ? "< 1 ngày" : `${x.toLocaleString("vi-VN")} ngày`)

function Bar({ value, max, className }: { value: number; max: number; className?: string }) {
  return (
    <div className="h-2.5 overflow-hidden rounded-full bg-muted">
      <div className={cn("h-full rounded-full transition-[width]", className)} style={{ width: `${max ? (value / max) * 100 : 0}%` }} />
    </div>
  )
}

function Metric({ label, value, hint }: { label: string; value: ReactNode; hint?: ReactNode }) {
  return (
    <div className="grid gap-0.5 rounded-lg border bg-muted/30 p-3">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className="font-heading text-xl font-bold tabular-nums">{value}</span>
      {hint && <span className="text-xs text-muted-foreground">{hint}</span>}
    </div>
  )
}

export function FunnelCard({ r, className }: { r: RecruitReport; className?: string }) {
  const base = r.funnel[0]?.count ?? 0
  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><Filter className="size-5 text-primary" />Phễu chuyển đổi</CardTitle>
        <CardDescription>Số hồ sơ đã đi tới từng bước (hồ sơ bị từ chối sau đó vẫn được tính ở các bước đã qua)</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        {r.funnel.map((f, i) => (
          <div key={f.stage} className="grid gap-1">
            <div className="flex items-center justify-between gap-2 text-sm">
              <span className="font-medium">{STATUS_LABEL[f.stage]}</span>
              <span className="flex items-center gap-2 tabular-nums text-muted-foreground">
                {i > 0 && f.step_rate != null && (
                  <span className="flex items-center gap-0.5 rounded bg-muted px-1.5 text-xs" title="So với bước trước">
                    <ArrowRight className="size-3" />{pct(f.step_rate)}
                  </span>
                )}
                <b className="text-foreground">{f.count}</b>{i > 0 && base > 0 ? ` · ${pct(f.rate)}` : ""}
              </span>
            </div>
            <Bar value={f.count} max={base} className={STATUS_BAR[f.stage]} />
          </div>
        ))}
      </CardContent>
    </Card>
  )
}

const STEPS: { key: keyof RecruitReport["timing"]; label: string; icon: typeof Clock }[] = [
  { key: "first_response", label: "NTD phản hồi lần đầu", icon: Clock },
  { key: "to_interview", label: "Hẹn phỏng vấn", icon: CalendarCheck },
  { key: "to_offer", label: "Gửi thư mời nhận việc", icon: FileSignature },
  { key: "to_hire", label: "Tuyển được (ứng viên nhận lời)", icon: CircleCheck },
]

export function TimingCard({ r, className }: { r: RecruitReport; className?: string }) {
  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><Timer className="size-5 text-violet-600" />Thời gian từ lúc nộp hồ sơ</CardTitle>
        <CardDescription>Trung vị số ngày tới từng mốc · n = số hồ sơ đã tới mốc</CardDescription>
      </CardHeader>
      <CardContent>
        <ol className="relative grid gap-4 border-l pl-5">
          {STEPS.map(({ key, label, icon: Icon }) => {
            const t = r.timing[key]
            return (
              <li key={key} className="relative">
                <span className="absolute -left-[31px] grid size-5 place-items-center rounded-full border bg-background"><Icon className="size-3 text-violet-600" /></span>
                <div className="flex items-baseline justify-between gap-2">
                  <span className="text-sm">{label}</span>
                  <span className="font-heading text-lg font-bold tabular-nums">{days(t.median_days)}</span>
                </div>
                <span className="text-xs text-muted-foreground">n = {t.n}</span>
              </li>
            )
          })}
        </ol>
      </CardContent>
    </Card>
  )
}

export function InterviewsCard({ r, className }: { r: RecruitReport; className?: string }) {
  const i = r.interviews
  const recTotal = Object.values(i.recommendations).reduce((a, b) => a + b, 0)
  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><CalendarCheck className="size-5 text-violet-600" />Phỏng vấn</CardTitle>
        <CardDescription>
          {i.total} buổi · {i.candidates} ứng viên{i.multi_round ? ` (${i.multi_round} người từ 2 vòng)` : ""} · {i.by_status.scheduled} sắp tới / chờ điểm danh · {i.by_status.cancelled} đã hủy
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <Metric label="Ứng viên xác nhận lịch" value={rate(i.confirm_rate)} hint={`${i.confirmed}/${i.answered} buổi đã trả lời`} />
          <Metric label="Vắng mặt" value={rate(i.no_show_rate)} hint={`${i.by_status.no_show} buổi`} />
          <Metric label="Kết luận Đạt" value={rate(i.pass_rate)} hint={`${i.pass} đạt · ${i.fail} không đạt`} />
          <Metric label="Điểm phiếu TB" value={i.avg_rating != null ? `${i.avg_rating.toLocaleString("vi-VN")}/5` : "—"} hint={`${i.scorecards} phiếu`} />
        </div>
        {recTotal > 0 && (
          <div className="grid gap-1.5">
            <span className="text-xs text-muted-foreground">Đề xuất trên phiếu đánh giá (của người phỏng vấn)</span>
            <div className="flex h-2.5 gap-0.5 overflow-hidden rounded-full">
              {(["strong_yes", "yes", "maybe", "no"] as const).map((k) => i.recommendations[k] ? (
                <div key={k} className={REC_BAR[k]} style={{ width: `${(i.recommendations[k] / recTotal) * 100}%` }} title={`${REC_LABEL[k]}: ${i.recommendations[k]}`} />
              ) : null)}
            </div>
            <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted-foreground">
              {(["strong_yes", "yes", "maybe", "no"] as const).map((k) => (
                <span key={k} className="flex items-center gap-1"><span className={cn("size-2 rounded-full", REC_BAR[k])} />{REC_LABEL[k]} {i.recommendations[k]}</span>
              ))}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
const REC_BAR = { strong_yes: "bg-emerald-600", yes: "bg-emerald-400", maybe: "bg-amber-400", no: "bg-rose-500" } as const

export function OffersCard({ r, className }: { r: RecruitReport; className?: string }) {
  const o = r.offers
  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><FileSignature className="size-5 text-emerald-600" />Thư mời nhận việc</CardTitle>
        <CardDescription>{o.sent} thư đã gửi{o.median_salary != null ? ` · lương đề nghị trung vị ${o.median_salary.toLocaleString("vi-VN")} triệu/tháng` : ""}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        <div className="flex items-end gap-3">
          <span className="font-heading text-4xl font-bold tabular-nums">{rate(o.acceptance_rate)}</span>
          <span className="pb-1 text-sm text-muted-foreground">tỷ lệ nhận lời<br />(trong số đã trả lời)</span>
        </div>
        <div className="grid grid-cols-2 gap-2 text-sm">
          <span className="flex items-center gap-2"><CircleCheck className="size-4 text-emerald-600" />Nhận lời <b className="ml-auto tabular-nums">{o.accepted}</b></span>
          <span className="flex items-center gap-2"><CircleX className="size-4 text-rose-600" />Từ chối <b className="ml-auto tabular-nums">{o.declined}</b></span>
          <span className="flex items-center gap-2"><Hourglass className="size-4 text-amber-600" />Chờ trả lời <b className="ml-auto tabular-nums">{o.pending}</b></span>
          <span className="flex items-center gap-2"><Ban className="size-4 text-muted-foreground" />Quá hạn <b className="ml-auto tabular-nums">{o.expired}</b></span>
        </div>
      </CardContent>
    </Card>
  )
}

export function RejectionsCard({ r, className }: { r: RecruitReport; className?: string }) {
  const x = r.rejections
  const max = Math.max(1, ...x.reasons.map((y) => y.count))
  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><UserX className="size-5 text-rose-600" />Hồ sơ kết thúc</CardTitle>
        <CardDescription>{x.total} hồ sơ · lý do là ghi chú nội bộ của NTD (ứng viên không thấy)</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        {x.total === 0 && <p className="text-sm text-muted-foreground">Chưa có hồ sơ nào bị từ chối.</p>}
        <div className="grid gap-2.5">
          {x.reasons.map((y) => (
            <div key={y.reason} className="grid gap-1">
              <div className="flex justify-between text-sm"><span>{REASON_LABEL[y.reason] ?? y.reason}</span><b className="tabular-nums">{y.count}</b></div>
              <Bar value={y.count} max={max} className="bg-rose-400" />
            </div>
          ))}
        </div>
        {x.total > 0 && (
          <div className="flex flex-wrap gap-1.5 text-xs">
            <span className="text-muted-foreground">Dừng ở bước:</span>
            {Object.entries(x.by_stage).filter(([, n]) => n).map(([s, n]) => (
              <span key={s} className="rounded-full border px-2 py-0.5">{STATUS_LABEL[s]} · <b>{n}</b></span>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}

const GROUP_LABEL = { advanced: "Được mời phỏng vấn trở lên", screened_out: "Bị từ chối trước phỏng vấn", pending: "Đang chờ xử lý" } as const
const GROUP_BAR = { advanced: "bg-primary", screened_out: "bg-rose-400", pending: "bg-slate-400" } as const

export function AlgorithmCard({ r, className }: { r: RecruitReport; className?: string }) {
  const a = r.algorithm
  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><Scale className="size-5 text-amber-600" />Điểm thuật toán so với lựa chọn của bạn</CardTitle>
        <CardDescription>Điểm phù hợp trung bình theo kết quả xử lý hồ sơ — để xem gợi ý của hệ thống có khớp với đánh giá thực tế không</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        <div className="grid gap-2.5">
          {(Object.keys(GROUP_LABEL) as (keyof typeof GROUP_LABEL)[]).map((k) => {
            const g = a.groups[k]
            return (
              <div key={k} className="grid gap-1">
                <div className="flex justify-between text-sm"><span>{GROUP_LABEL[k]} <span className="text-xs text-muted-foreground">({g.n})</span></span>
                  <b className="tabular-nums">{g.avg_score != null ? pct(g.avg_score) : "—"}</b></div>
                <Bar value={g.avg_score ?? 0} max={1} className={GROUP_BAR[k]} />
              </div>
            )
          })}
        </div>
        <div className="flex items-center gap-3 rounded-lg border bg-amber-50/60 p-3 text-sm">
          <Gauge className="size-5 shrink-0 text-amber-600" />
          <span>{a.advanced
            ? <><b>{a.advanced_in_top_k}/{a.advanced}</b> hồ sơ được mời phỏng vấn nằm trong <b>top {a.top_k}</b> bảng xếp hạng của tin ({rate(a.advanced_in_top_k_rate)}).</>
            : "Chưa có hồ sơ nào được mời phỏng vấn."}</span>
        </div>
        <p className="text-xs text-muted-foreground">Hệ thống chỉ gợi ý thứ tự; quyết định mời, tuyển hay từ chối luôn do nhà tuyển dụng. Số liệu này không được dùng để chấm lại điểm.</p>
      </CardContent>
    </Card>
  )
}

// tìm ứng viên chủ động: lời mời ứng tuyển gửi ứng viên đã cho phép tìm thấy hồ sơ
export function SourcingCard({ s, className }: { s: NonNullable<RecruitReport["sourcing"]>; className?: string }) {
  const items: [ReactNode, string, ReactNode][] = [
    [<Send className="size-4 text-sky-600" />, "Lời mời đã gửi", s.sent],
    [<CircleCheck className="size-4 text-emerald-600" />, "Ứng viên nộp hồ sơ", s.applied],
    [<Hourglass className="size-4 text-amber-600" />, "Chờ trả lời", s.pending],
    [<CircleX className="size-4 text-muted-foreground" />, "Không quan tâm", s.declined],
    [<Timer className="size-4 text-violet-600" />, "Trung vị tới khi nộp", days(s.to_apply.median_days)],
    [<Gauge className="size-4 text-primary" />, "Mức phù hợp TB lúc mời", s.avg_score != null ? pct(s.avg_score) : "—"],
  ]
  return (
    <Card className={className} data-testid="sourcing-card">
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><UserSearch className="size-5 text-sky-600" />Tìm ứng viên chủ động</CardTitle>
        <CardDescription>Lời mời ứng tuyển gửi ứng viên đã cho phép tìm thấy hồ sơ — ứng viên tự quyết định nộp hay không</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4 md:grid-cols-[auto_1fr] md:items-center">
        <div className="flex items-end gap-3 md:pr-6">
          <span className="font-heading text-4xl font-bold tabular-nums">{rate(s.apply_rate)}</span>
          <span className="pb-1 text-sm text-muted-foreground">ứng viên được mời<br />đã nộp hồ sơ</span>
        </div>
        <div className="grid grid-cols-2 gap-2 text-sm lg:grid-cols-3">
          {items.map(([icon, label, v]) => (
            <span key={label} className="flex items-center gap-2 rounded-lg bg-muted/40 px-3 py-2">{icon}{label}<b className="ml-auto tabular-nums">{v}</b></span>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}
