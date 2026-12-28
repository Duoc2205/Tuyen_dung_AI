import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  ArrowLeft, BriefcaseBusiness, CalendarClock, CalendarDays, ChartColumn, Check, CircleCheck, CircleX, Clock, Columns3, Download, Eye, EyeOff,
  DoorOpen, FileSignature, Filter, Flag, Gauge, History, Hourglass, Inbox, Info, KanbanSquare, Lightbulb, List, ListTodo, LoaderCircle, Mail, MapPin, Pencil,
  Phone, Plus, RotateCcw, Search, ShieldCheck, Star, TrendingUp, TriangleAlert, Trophy, UserRound, UserSearch, Users, Wallet, Zap,
} from "lucide-react"
import { useEffect, useState, type FormEvent } from "react"
import { Link, useParams, useSearchParams } from "react-router-dom"
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"
import { toast } from "sonner"

import { JobCheckPanel } from "@/components/JobCheck"
import { TalentPool } from "@/components/talent"
import { EmptyState, Loading, PageHeader, ScoreRing, StatCard, StatusBadge, categoryIcon } from "@/components/common"
import { Badge } from "@/components/ui/badge"
import { Button, buttonVariants } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import { InterviewRounds, MODE_ICON, NextActions, ResponseBadge, Stars, TimelineList, Where, interviewState, usePipeline } from "@/components/pipeline"
import { api, type AppStatus, type CalendarItem, type Job, type JobInput, type RecruiterApplication, type TodoItem } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import {
  EDU_LABEL, MODE_LABEL, PART_LABEL, REC_LABEL, REC_STYLE, REJECT_LABEL, STATUS_BAR, STATUS_LABEL, STATUS_ORDER, WORK_TYPE_LABEL, categoryName, daysLeft,
  fmtDate, fmtDateTime, fmtTime, months, pct, salary, timeAgo, titleCase,
} from "@/lib/labels"
import { cn } from "@/lib/utils"

const EMPTY: JobInput = { title: "", category: null, description: "", requirements: "", skills: [], edu_min: "khong_yeu_cau",
  exp_months: 0, location: "", salary_min: null, salary_max: null, is_open: true, deadline: null, auto_review_min: null, work_type: "full_time" }

// ---------------- Việc cần làm (tổng quan) ----------------
const TODO_META: Record<TodoItem["kind"], { icon: typeof Clock; tone: string; text: (t: TodoItem, who: string) => string; cta: string }> = {
  reschedule: { icon: TriangleAlert, tone: "bg-amber-100 text-amber-800", cta: "Đổi lịch",
    text: (t, who) => `${who} xin đổi lịch phỏng vấn vòng ${t.round}${t.note ? `: “${t.note}”` : ""}` },
  offer_expired: { icon: Hourglass, tone: "bg-rose-100 text-rose-700", cta: "Gia hạn / kết thúc",
    text: (t, who) => `Lời mời nhận việc cho ${who} đã quá hạn (${fmtDate(t.at)}), chưa có trả lời` },
  need_result: { icon: Flag, tone: "bg-sky-100 text-sky-700", cta: "Kết luận",
    text: (t, who) => `Đã có phiếu vòng ${t.round} của ${who} — chưa kết luận Đạt / Không đạt` },
  need_scorecard: { icon: Star, tone: "bg-violet-100 text-violet-700", cta: "Đánh giá",
    text: (t, who) => `Phỏng vấn vòng ${t.round} với ${who} đã diễn ra (${fmtDate(t.at)}) — chưa có phiếu đánh giá` },
  offer_due: { icon: Clock, tone: "bg-amber-50 text-amber-700", cta: "Xem",
    text: (t, who) => `Lời mời nhận việc cho ${who} hết hạn trả lời ngày ${fmtDate(t.at)}` },
  stale: { icon: Inbox, tone: "bg-slate-100 text-slate-700", cta: "Xem hồ sơ",
    text: (t, who) => `Hồ sơ của ${who} chờ xem xét từ ${timeAgo(t.at)}` },
}

function TodoCard({ items }: { items: TodoItem[] }) {
  return (
    <Card>
      <CardHeader className="flex items-center justify-between gap-2">
        <div><CardTitle className="flex items-center gap-2"><ListTodo className="size-5 text-primary" />Việc cần làm
          {items.length > 0 && <span className="rounded-full bg-primary px-2 text-xs text-primary-foreground tabular-nums">{items.length}</span>}</CardTitle>
          <CardDescription>Hệ thống nhắc việc tồn đọng; mọi quyết định vẫn do bạn thực hiện</CardDescription></div>
      </CardHeader>
      <CardContent>
        {items.length === 0 ? (
          <p className="flex items-center gap-2 text-sm text-muted-foreground"><CircleCheck className="size-4 text-emerald-600" />Không có việc tồn đọng — hồ sơ đều được xử lý đúng hạn.</p>
        ) : (
          <div className="grid gap-2 md:grid-cols-2">
            {items.slice(0, 8).map((t, i) => {
              const m = TODO_META[t.kind]
              const who = t.candidate ?? `ứng viên #${t.application_id}`
              return (
                <Link key={i} to={`/recruiter/applications/${t.application_id}${t.interview_id ? `/interviews/${t.interview_id}` : ""}`}
                  className="group flex items-start gap-3 rounded-lg border p-3 transition-colors hover:border-primary/40 hover:bg-muted/40">
                  <span className={cn("grid size-8 shrink-0 place-items-center rounded-lg", m.tone)}><m.icon className="size-4" /></span>
                  <span className="grid min-w-0 flex-1 gap-0.5">
                    <span className="line-clamp-2 text-sm">{m.text(t, who)}</span>
                    <span className="truncate text-xs text-muted-foreground">{t.job_title}</span>
                  </span>
                  <span className="shrink-0 self-center text-xs font-medium text-primary group-hover:underline">{m.cta}</span>
                </Link>
              )
            })}
          </div>
        )}
      </CardContent>
    </Card>
  )
}

// các bước của hồ sơ (trang chi tiết NTD); bị từ chối thì đánh dấu đỏ ở bước đã dừng
const STEPS = ["submitted", "reviewing", "interview", "offered", "hired"] as const
function PipelineSteps({ status }: { status: AppStatus }) {
  const cur = STEPS.indexOf(status as (typeof STEPS)[number])
  return (
    <ol className="flex items-center" aria-label="Các bước tuyển dụng">
      {STEPS.map((k, i) => {
        const reached = status !== "rejected" && i <= cur
        return (
          <li key={k} className="flex flex-1 items-center last:flex-none">
            <span className="flex items-center gap-2">
              <span className={cn("grid size-6 place-items-center rounded-full border-2 text-[11px] font-semibold",
                reached ? "border-primary bg-primary text-primary-foreground" : "border-muted-foreground/25 text-muted-foreground",
                i === cur && "ring-4 ring-primary/15")}>{reached && i < cur ? <Check className="size-3" /> : i + 1}</span>
              <span className={cn("hidden whitespace-nowrap text-xs md:inline", reached ? "font-medium" : "text-muted-foreground")}>{STATUS_LABEL[k]}</span>
            </span>
            {i < STEPS.length - 1 && <span className={cn("mx-2 h-0.5 flex-1", reached && i < cur ? "bg-primary" : "bg-muted")} />}
          </li>
        )
      })}
      {status === "rejected" && <li className="ml-3 shrink-0"><StatusBadge status="rejected" /></li>}
    </ol>
  )
}

// ---------------- Lịch phỏng vấn của công ty ----------------
export function InterviewsPage() {
  const cal = useQuery({ queryKey: ["calendar"], queryFn: api.interviewCalendar })
  const [tab, setTab] = useState<"upcoming" | "review" | "done">("upcoming")
  const now = Date.now()
  const items = (cal.data ?? []).filter((x) => x.interview.status !== "cancelled")
  const future = (x: CalendarItem) => x.interview.status === "scheduled" && new Date(x.interview.at).getTime() > now
  // cần xử lý: hồ sơ còn ở bước phỏng vấn mà buổi đã qua giờ nhưng chưa điểm danh / chưa có phiếu / chưa kết luận
  const pending = (x: CalendarItem) => x.app_status === "interview" && !future(x)
    && (x.interview.status === "scheduled" || (x.interview.status === "done" && (!x.interview.scorecard || !x.interview.result)))
  const groups = {
    upcoming: items.filter(future),
    review: items.filter(pending).reverse(),
    done: items.filter((x) => !future(x) && !pending(x)).reverse(),
  }
  const week = groups.upcoming.filter((x) => new Date(x.interview.at).getTime() < now + 7 * 86400000).length
  const list = groups[tab]
  const byDay = list.reduce<Record<string, CalendarItem[]>>((m, x) => {
    const k = new Date(x.interview.at).toLocaleDateString("vi-VN", { weekday: "long", day: "2-digit", month: "2-digit", year: "numeric" })
    ;(m[k] ??= []).push(x)
    return m
  }, {})
  const TABS = [["upcoming", "Sắp tới"], ["review", "Cần xử lý"], ["done", "Đã xong"]] as const
  return (
    <>
      <PageHeader icon={CalendarDays} title="Lịch phỏng vấn" description="Mọi buổi phỏng vấn của công ty, theo ngày. Ứng viên xác nhận hoặc xin đổi lịch ngay trên hệ thống." />
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <StatCard icon={CalendarClock} label="Sắp tới" value={groups.upcoming.length} hint={`${week} buổi trong 7 ngày`} tone="violet" />
        <StatCard icon={Star} label="Cần xử lý" value={groups.review.length} hint="Chờ điểm danh, phiếu hoặc kết luận" tone="amber" />
        <StatCard icon={CircleCheck} label="Đã xong" value={groups.done.length} hint="30 ngày gần đây" tone="green" />
      </div>
      <div className="flex flex-wrap gap-2" role="tablist">
        {TABS.map(([k, label]) => (
          <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
            className={cn("flex items-center gap-2 rounded-full border px-3.5 py-1.5 text-sm transition-colors",
              tab === k ? "border-primary bg-primary text-primary-foreground" : "bg-background hover:border-primary/50")}>
            {label}<span className={cn("rounded-full px-1.5 text-xs tabular-nums", tab === k ? "bg-white/20" : "bg-muted")}>{groups[k].length}</span>
          </button>
        ))}
      </div>
      {cal.isLoading && <Loading />}
      {cal.data && list.length === 0 && (
        <EmptyState icon={CalendarDays} title={tab === "upcoming" ? "Chưa có lịch phỏng vấn sắp tới" : tab === "review" ? "Không có buổi nào cần xử lý" : "Chưa có buổi phỏng vấn nào xong"}
          description="Hẹn phỏng vấn từ trang hồ sơ ứng viên của từng tin tuyển dụng." />
      )}
      <div className="grid gap-5">
        {Object.entries(byDay).map(([day, xs]) => (
          <section key={day} className="grid gap-2">
            <h2 className="text-sm font-semibold capitalize text-muted-foreground">{day}</h2>
            {xs.map((x) => {
              const iv = x.interview
              const end = new Date(new Date(iv.at).getTime() + iv.duration_min * 60000).toISOString()
              const Icon = MODE_ICON[iv.mode]
              return (
                <Card key={iv.id} className="transition-shadow hover:shadow-md">
                  <CardContent className="flex flex-wrap items-center gap-4">
                    <div className="grid w-24 shrink-0 justify-items-center rounded-lg bg-violet-50 py-2 text-violet-800">
                      <span className="text-lg font-bold tabular-nums leading-none">{fmtTime(iv.at)}</span>
                      <span className="text-[11px]">đến {fmtTime(end)}</span>
                    </div>
                    <div className="grid min-w-0 flex-1 basis-64 gap-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Link to={`/recruiter/applications/${x.application_id}`} className="font-medium hover:text-primary">
                          {x.candidate ?? `Ứng viên ẩn danh #${x.application_id}`}</Link>
                        <Badge variant="outline">Vòng {iv.round}</Badge>
                        <span className="flex items-center gap-1 text-xs text-muted-foreground"><Icon className="size-3.5" />{MODE_LABEL[iv.mode]}</span>
                        {tab === "upcoming" ? <ResponseBadge r={iv.candidate_response} />
                          : <span className={cn("rounded-full px-2 py-0.5 text-xs font-medium", interviewState(iv).cls)}>{interviewState(iv).label}</span>}
                        {iv.scorecard && <><Stars value={iv.scorecard.avg} /><span className={cn("rounded-full px-2 py-0.5 text-xs font-medium", REC_STYLE[iv.scorecard.recommendation])}>{REC_LABEL[iv.scorecard.recommendation]}</span></>}
                      </div>
                      <Link to={`/recruiter/jobs/${x.job_id}`} className="truncate text-sm text-muted-foreground hover:text-primary">{x.job_title}</Link>
                      <div className="text-xs text-muted-foreground"><Where iv={iv} /></div>
                      {iv.candidate_response === "reschedule" && iv.response_note && tab === "upcoming" &&
                        <p className="rounded-md bg-amber-50 p-2 text-xs text-amber-900">Ứng viên: “{iv.response_note}”</p>}
                    </div>
                    <div className="flex items-center gap-2">
                      <ScoreRing value={x.score} size={40} stroke={4} />
                      {tab === "upcoming" && <Button size="sm" variant="ghost" onClick={() => api.downloadIcs(iv.id).catch((e) => toast.error(e.message))}><Download />.ics</Button>}
                      <Link to={`/recruiter/applications/${x.application_id}/interviews/${iv.id}`}
                        className={buttonVariants({ size: "sm", variant: tab === "done" ? "outline" : "default" })}><DoorOpen />Phòng phỏng vấn</Link>
                    </div>
                  </CardContent>
                </Card>
              )
            })}
          </section>
        ))}
      </div>
    </>
  )
}

// ---------------- Tổng quan nhà tuyển dụng ----------------
const FUNNEL = ["submitted", "reviewing", "interview", "offered", "hired"] as const

// thanh phân bố trạng thái hồ sơ của một tin (mỗi đoạn = một trạng thái)
function StatusMix({ by, total, className }: { by: Record<string, number>; total: number; className?: string }) {
  return (
    <div className={cn("flex h-2 overflow-hidden rounded-full bg-muted", className)}>
      {total > 0 && STATUS_ORDER.map((k) => by[k] ? (
        <div key={k} className={STATUS_BAR[k]} style={{ width: `${(by[k] / total) * 100}%` }} title={`${STATUS_LABEL[k]}: ${by[k]}`} />
      ) : null)}
    </div>
  )
}

export function RecruiterDashboard() {
  const { user } = useAuth()
  const s = useQuery({ queryKey: ["recruiter-summary"], queryFn: api.recruiterSummary })
  const d = s.data
  const daily = d?.daily.map((x) => ({ ...x, label: new Date(x.date).toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" }) })) ?? []
  const reached = (i: number) => FUNNEL.slice(i).reduce((n, k) => n + (d?.by_status[k] ?? 0), 0)  // đã tới bước i trở lên
  const toReview = d?.recent.filter((a) => a.status === "submitted") ?? []
  return (
    <>
      <section className="relative overflow-hidden rounded-2xl bg-hero p-6 md:p-8">
        <div className="absolute -right-16 -top-16 size-56 rounded-full bg-white/10" aria-hidden />
        <div className="relative flex flex-wrap items-end justify-between gap-4">
          <div className="grid gap-1">
            <span className="text-sm text-white/75">Tổng quan tuyển dụng</span>
            <h1 className="text-2xl font-bold tracking-tight md:text-3xl">{d?.company_name ?? user?.full_name}</h1>
            <p className="text-white/85">
              {d ? <>{d.jobs_open} tin đang mở · <b>{d.new_7d}</b> hồ sơ mới trong 7 ngày · {d.upcoming_interviews.length} lịch phỏng vấn sắp tới</> : "Đang tải…"}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link to="/recruiter/jobs?new=1" className={buttonVariants({ variant: "secondary" })}><Plus />Đăng tin mới</Link>
            <Link to="/recruiter/jobs" className={cn(buttonVariants({ variant: "outline" }), "border-white/40 bg-white/10 text-white hover:bg-white/20 hover:text-white")}>
              <BriefcaseBusiness />Quản lý tin</Link>
          </div>
        </div>
      </section>

      <div className="grid grid-cols-2 gap-3 md:gap-4 lg:grid-cols-4">
        <StatCard icon={BriefcaseBusiness} label="Tin đang mở" value={d?.jobs_open ?? 0} hint={`${d?.jobs_total ?? 0} tin đã đăng`} />
        <StatCard icon={Users} label="Tổng hồ sơ" value={d?.applicants ?? 0} hint={`${d?.new_7d ?? 0} hồ sơ trong 7 ngày`} tone="violet" />
        <StatCard icon={Gauge} label="Phù hợp trung bình" value={d?.avg_score != null ? pct(d.avg_score) : "—"} hint="Do thuật toán so khớp tính" tone="amber" />
        <StatCard icon={Trophy} label="Đã tuyển" value={d?.by_status.hired ?? 0} hint={`${d?.by_status.interview ?? 0} đang phỏng vấn`} tone="green" />
      </div>

      {d && <TodoCard items={d.todo} />}

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><TrendingUp className="size-5 text-primary" />Hồ sơ nhận được 14 ngày qua</CardTitle>
            <CardDescription>Số hồ sơ ứng tuyển mỗi ngày, cho tất cả tin của công ty</CardDescription>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={daily} margin={{ left: -20, right: 8 }}>
                <defs>
                  <linearGradient id="fillDaily" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="var(--color-chart-1)" stopOpacity={0.35} />
                    <stop offset="100%" stopColor="var(--color-chart-1)" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid vertical={false} strokeOpacity={0.3} />
                <XAxis dataKey="label" fontSize={11} tickLine={false} interval={1} />
                <YAxis allowDecimals={false} fontSize={11} tickLine={false} axisLine={false} />
                <Tooltip formatter={(v) => [v, "Hồ sơ"]} labelFormatter={(l) => `Ngày ${l}`} />
                <Area type="monotone" dataKey="count" stroke="var(--color-chart-1)" strokeWidth={2} fill="url(#fillDaily)" />
              </AreaChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader className="flex items-start justify-between gap-2">
            <div><CardTitle className="flex items-center gap-2"><Filter className="size-5 text-primary" />Phễu tuyển dụng</CardTitle>
              <CardDescription>Hồ sơ đang ở từng bước trở lên · {d?.by_status.rejected ?? 0} hồ sơ bị từ chối</CardDescription></div>
            <Link to="/recruiter/reports" className={buttonVariants({ variant: "outline", size: "sm" })}>Báo cáo</Link>
          </CardHeader>
          <CardContent className="grid gap-2.5">
            {FUNNEL.map((k, i) => {
              const n = reached(i), base = reached(0)
              return (
                <div key={k} className="grid gap-1">
                  <div className="flex items-center justify-between text-sm">
                    <span>{STATUS_LABEL[k]}</span>
                    <span className="tabular-nums text-muted-foreground"><b className="text-foreground">{n}</b>{i > 0 && base > 0 ? ` · ${Math.round((n / base) * 100)}%` : ""}</span>
                  </div>
                  <div className="h-2.5 overflow-hidden rounded-full bg-muted">
                    <div className={cn("h-full rounded-full", STATUS_BAR[k])} style={{ width: `${base ? (n / base) * 100 : 0}%` }} />
                  </div>
                </div>
              )
            })}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <CardHeader className="flex items-center justify-between gap-2">
            <div><CardTitle className="flex items-center gap-2"><Inbox className="size-5 text-primary" />Hồ sơ mới nhất</CardTitle>
              <CardDescription>{toReview.length ? `${toReview.length} hồ sơ chưa xem xét` : "Đã xem hết hồ sơ mới"}</CardDescription></div>
          </CardHeader>
          <CardContent className="grid gap-1">
            {d?.recent.length === 0 && <p className="text-sm text-muted-foreground">Chưa có hồ sơ. Đăng tin để bắt đầu nhận ứng viên.</p>}
            {d?.recent.map((a) => (
              <Link key={a.id} to={`/recruiter/applications/${a.id}`} className="flex items-center gap-3 rounded-lg p-2 hover:bg-muted">
                <ScoreRing value={a.score} size={40} stroke={4} />
                <div className="grid min-w-0 flex-1">
                  <span className="flex items-center gap-2 truncate text-sm font-medium">Ứng viên ẩn danh #{a.id}
                    {a.status === "submitted" && <span className="size-2 rounded-full bg-primary" title="Chưa xem xét" />}</span>
                  <span className="truncate text-xs text-muted-foreground">{a.job_title} · {timeAgo(a.created_at)}</span>
                </div>
                <StatusBadge status={a.status} />
              </Link>
            ))}
          </CardContent>
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader className="flex items-center justify-between gap-2"><CardTitle className="flex items-center gap-2"><CalendarClock className="size-5 text-violet-600" />Lịch phỏng vấn sắp tới</CardTitle>
            <Link to="/recruiter/interviews" className={buttonVariants({ variant: "outline", size: "sm" })}>Xem lịch</Link></CardHeader>
          <CardContent className="grid gap-2">
            {d?.upcoming_interviews.length === 0 && <p className="text-sm text-muted-foreground">Chưa có lịch hẹn nào.</p>}
            {d?.upcoming_interviews.map((a) => {
              const t = new Date(a.interview_at!)
              return (
                <Link key={a.id} to={`/recruiter/applications/${a.id}`} className="flex items-center gap-3 rounded-lg border p-2.5 hover:border-violet-300 hover:bg-violet-50/50">
                  <div className="grid w-12 shrink-0 justify-items-center rounded-md bg-violet-100 py-1 text-violet-800">
                    <span className="text-lg font-bold leading-none">{t.getDate()}</span>
                    <span className="text-[10px] uppercase">th {t.getMonth() + 1}</span>
                  </div>
                  <div className="grid min-w-0 flex-1 text-sm">
                    <span className="truncate font-medium">{t.toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })} · {a.job_title}</span>
                    <span className="truncate text-xs text-muted-foreground">{a.interview_location}</span>
                  </div>
                </Link>
              )
            })}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <CardHeader className="flex items-center justify-between gap-2">
            <div><CardTitle className="flex items-center gap-2"><ChartColumn className="size-5 text-primary" />Hiệu quả từng tin</CardTitle>
              <CardDescription>Số hồ sơ, mức phù hợp và phân bố trạng thái</CardDescription></div>
            <Link to="/recruiter/jobs" className={buttonVariants({ variant: "outline", size: "sm" })}>Tất cả tin</Link>
          </CardHeader>
          <CardContent className="grid gap-3">
            {d?.per_job.length === 0 && <p className="text-sm text-muted-foreground">Chưa có tin nào.</p>}
            {d?.per_job.slice(0, 5).map((j) => (
              <Link key={j.job_id} to={`/recruiter/jobs/${j.job_id}`} className="grid gap-2 rounded-lg border p-3 hover:border-primary/40">
                <div className="flex items-center justify-between gap-3 text-sm">
                  <span className="truncate font-medium">{j.title}</span>
                  <span className="shrink-0 text-xs text-muted-foreground">{j.applicants} hồ sơ{j.new_7d ? ` · +${j.new_7d} mới` : ""} · TB {j.avg_score != null ? pct(j.avg_score) : "—"}</span>
                </div>
                <StatusMix by={j.by_status} total={j.applicants} />
              </Link>
            ))}
            <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted-foreground">
              {STATUS_ORDER.map((k) => <span key={k} className="flex items-center gap-1"><span className={cn("size-2 rounded-full", STATUS_BAR[k])} />{STATUS_LABEL[k]}</span>)}
            </div>
          </CardContent>
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader><CardTitle className="flex items-center gap-2"><Lightbulb className="size-5 text-amber-600" />Kỹ năng ứng viên hay thiếu</CardTitle>
            <CardDescription>Yêu cầu trong tin của bạn mà nhiều hồ sơ chưa đáp ứng — cân nhắc nếu tin khó tuyển</CardDescription></CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {d?.top_missing_skills.length === 0 && <p className="text-sm text-muted-foreground">Chưa đủ dữ liệu.</p>}
            {d?.top_missing_skills.map((x) => (
              <span key={x.skill} className="flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-sm text-amber-900">
                {x.skill}<span className="text-xs text-amber-700/70">{x.count}</span>
              </span>
            ))}
          </CardContent>
        </Card>
      </div>
    </>
  )
}

// ---------------- Tin tuyển dụng của công ty ----------------
export function MyJobsPage() {
  const qc = useQueryClient()
  const jobs = useQuery({ queryKey: ["my-jobs"], queryFn: api.myJobs })
  const summary = useQuery({ queryKey: ["recruiter-summary"], queryFn: api.recruiterSummary })
  const [editing, setEditing] = useState<Job | "new" | null>(new URLSearchParams(location.search).has("new") ? "new" : null)
  const [reopen, setReopen] = useState(false)
  // mở lại tin đã đóng (kể cả tin tự đóng khi quá hạn): hạn đã qua bị bỏ để NTD chọn hạn mới
  const reopenJob = (j: Job) => {
    setReopen(true)
    setEditing({ ...j, is_open: true, deadline: j.deadline && j.deadline < new Date().toISOString().slice(0, 10) ? null : j.deadline })
  }
  const [tab, setTab] = useState<"open" | "closed" | "all">("open")
  const [q, setQ] = useState("")
  const close = useMutation({
    mutationFn: api.closeJob,
    onSuccess: () => { toast("Đã đóng tin"); qc.invalidateQueries({ queryKey: ["my-jobs"] }); qc.invalidateQueries({ queryKey: ["recruiter-summary"] }) },
  })
  const stat = (id: number) => summary.data?.per_job.find((p) => p.job_id === id)
  const all = jobs.data ?? []
  const list = all.filter((j) => (tab === "all" || (tab === "open") === j.is_open) && j.title.toLowerCase().includes(q.trim().toLowerCase()))
  const tabs = [["open", "Đang mở", all.filter((j) => j.is_open).length], ["closed", "Đã đóng", all.filter((j) => !j.is_open).length], ["all", "Tất cả", all.length]] as const
  return (
    <>
      <PageHeader icon={BriefcaseBusiness} title="Tin tuyển dụng" description="Quản lý tin đã đăng và xem ứng viên đã xếp hạng cho từng tin."
        actions={<Button onClick={() => setEditing("new")}><Plus />Đăng tin mới</Button>} />
      {jobs.isLoading && <Loading />}
      {jobs.data?.length === 0 && <EmptyState icon={BriefcaseBusiness} title="Chưa có tin nào" description="Đăng tin đầu tiên để nhận hồ sơ ứng viên."
        action={<Button onClick={() => setEditing("new")}><Plus />Đăng tin đầu tiên</Button>} />}
      {!!all.length && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-2" role="tablist">
              {tabs.map(([k, l, n]) => (
                <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
                  className={cn("flex items-center gap-2 rounded-full border px-3.5 py-1.5 text-sm transition-colors",
                    tab === k ? "border-primary bg-primary text-primary-foreground" : "bg-background hover:border-primary/50")}>
                  {l}<span className={cn("rounded-full px-1.5 text-xs tabular-nums", tab === k ? "bg-white/20" : "bg-muted")}>{n}</span>
                </button>
              ))}
            </div>
            <div className="relative w-full sm:w-64">
              <Search className="absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Tìm theo chức danh…" className="pl-8" />
            </div>
          </div>
          {list.length === 0 && <p className="py-8 text-center text-sm text-muted-foreground">Không có tin nào ở mục này.</p>}
          <div className="grid gap-4 md:grid-cols-2">
            {list.map((j) => {
              const st = stat(j.id)
              const Icon = categoryIcon(j.category)
              return (
                <Card key={j.id} data-testid="job-card" className={cn("transition-shadow hover:shadow-md", !j.is_open && "opacity-75")}>
                  <CardContent className="grid gap-4">
                    <div className="flex items-start gap-3">
                      <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-primary/10 text-primary"><Icon className="size-5" /></span>
                      <div className="grid min-w-0 flex-1 gap-0.5">
                        <div className="flex items-start justify-between gap-2">
                          <Link to={`/recruiter/jobs/${j.id}`} className="line-clamp-1 font-semibold hover:text-primary">{j.title}</Link>
                          {j.is_open ? <Badge className="shrink-0 bg-emerald-50 text-emerald-700">Đang mở</Badge> : <Badge variant="secondary" className="shrink-0">Đã đóng</Badge>}
                        </div>
                        <span className="truncate text-xs text-muted-foreground">{categoryName(j.category)}</span>
                        <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-muted-foreground">
                          <span className="inline-flex items-center gap-1"><MapPin className="size-3" />{j.location ? titleCase(j.location) : "—"}</span>
                          <span className="inline-flex items-center gap-1"><Wallet className="size-3" />{salary(j.salary_min, j.salary_max)}</span>
                          <span className="inline-flex items-center gap-1"><Clock className="size-3" />Đăng {timeAgo(j.created_at)}</span>
                          {j.deadline && <span className="inline-flex items-center gap-1"><CalendarClock className="size-3" />Hạn {new Date(j.deadline).toLocaleDateString("vi-VN")}</span>}
                          {j.auto_review_min != null && <span className="inline-flex items-center gap-1 text-primary"><Zap className="size-3" />Tự sàng lọc ≥{pct(j.auto_review_min)}</span>}
                        </div>
                      </div>
                    </div>
                    <div className="grid grid-cols-3 gap-2 text-center">
                      {[["Hồ sơ", String(st?.applicants ?? 0)], ["Mới 7 ngày", String(st?.new_7d ?? 0)], ["Điểm cao nhất", st?.top_score != null ? pct(st.top_score) : "—"]].map(([l, v]) => (
                        <div key={l} className="rounded-lg bg-muted/50 p-2"><div className="text-lg font-semibold tabular-nums">{v}</div><div className="text-[11px] text-muted-foreground">{l}</div></div>
                      ))}
                    </div>
                    <StatusMix by={st?.by_status ?? {}} total={st?.applicants ?? 0} />
                    <div className="flex flex-wrap justify-end gap-1">
                      {j.is_open
                        ? <Button size="sm" variant="ghost" className="text-muted-foreground" onClick={() => close.mutate(j.id)}>Đóng tin</Button>
                        : <Button size="sm" variant="outline" onClick={() => reopenJob(j)}><RotateCcw />Mở lại tin</Button>}
                      <Button size="sm" variant="outline" onClick={() => setEditing(j)}><Pencil />Sửa</Button>
                      {j.is_open && <Link to={`/recruiter/jobs/${j.id}?view=talent`} className={buttonVariants({ size: "sm", variant: "outline" })}
                        title="Ứng viên đã cho phép tìm thấy hồ sơ, chưa nộp vào tin này"><UserSearch />Tìm ứng viên</Link>}
                      <Link to={`/recruiter/jobs/${j.id}`} className={buttonVariants({ size: "sm" })}><Users />Ứng viên</Link>
                    </div>
                  </CardContent>
                </Card>
              )
            })}
          </div>
        </>
      )}
      <JobForm job={editing} reopen={reopen} onClose={() => { setEditing(null); setReopen(false) }} />
    </>
  )
}

function JobForm({ job, onClose, reopen = false }: { job: Job | "new" | null; onClose: () => void; reopen?: boolean }) {
  const qc = useQueryClient()
  const cats = useQuery({ queryKey: ["categories"], queryFn: api.categories })
  const [v, setV] = useState<JobInput>(EMPTY)
  const check = useMutation({ mutationFn: () => api.checkJob(v, job && job !== "new" ? job.id : undefined), onError: (e) => toast.error(e.message) })
  useEffect(() => {
    setV(job && job !== "new" ? { ...job } : EMPTY)
    check.reset()
  }, [job])  // eslint-disable-line react-hooks/exhaustive-deps
  const save = useMutation({
    mutationFn: () => (job && job !== "new" ? api.updateJob(job.id, v) : api.createJob(v)),
    onSuccess: () => {
      toast.success(job === "new" ? "Đã đăng tin" : reopen ? "Đã mở lại tin" : "Đã lưu tin · điểm các hồ sơ đã nộp được chấm lại theo yêu cầu mới")
      qc.invalidateQueries({ queryKey: ["my-jobs"] })
      qc.invalidateQueries({ queryKey: ["recruiter-summary"] })
      onClose()
    },
    onError: (e) => toast.error(e.message),
  })
  const set = <K extends keyof JobInput>(k: K, val: JobInput[K]) => setV((p) => ({ ...p, [k]: val }))
  const num = (s: string) => (s === "" ? null : Number(s))
  const submit = (e: FormEvent) => { e.preventDefault(); save.mutate() }
  return (
    <Dialog open={!!job} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-3xl">
        <DialogHeader><DialogTitle>{job === "new" ? "Đăng tin mới" : reopen ? "Mở lại tin" : "Sửa tin"}</DialogTitle></DialogHeader>
        {reopen && <p className="rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-800">Tin đang đóng. Kiểm tra nội dung, chọn hạn nộp hồ sơ mới (nếu cần) rồi bấm lưu để mở lại — ứng viên đã nộp trước đó được giữ nguyên.</p>}
        <form onSubmit={submit} className="grid gap-3">
          <div className="grid gap-1.5"><Label>Chức danh</Label><Input required value={v.title} onChange={(e) => set("title", e.target.value)} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-1.5"><Label>Nhóm ngành</Label>
              <Select items={Object.fromEntries(cats.data?.map((c) => [c.slug, c.name]) ?? [])} value={v.category ?? ""} onValueChange={(x) => set("category", x)}>
                <SelectTrigger className="w-full"><SelectValue placeholder="Chọn" /></SelectTrigger>
                <SelectContent>{cats.data?.map((c) => <SelectItem key={c.slug} value={c.slug}>{c.name}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div className="grid gap-1.5"><Label>Học vấn tối thiểu</Label>
              <Select items={EDU_LABEL} value={v.edu_min} onValueChange={(x) => x && set("edu_min", x)}>
                <SelectTrigger className="w-full"><SelectValue /></SelectTrigger>
                <SelectContent>{Object.entries(EDU_LABEL).map(([k, l]) => <SelectItem key={k} value={k}>{l}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div className="grid gap-1.5"><Label>Kinh nghiệm tối thiểu (tháng)</Label>
              <Input type="number" min={0} value={v.exp_months} onChange={(e) => set("exp_months", Number(e.target.value))} /></div>
            <div className="grid gap-1.5"><Label>Hình thức làm việc</Label>
              <Select items={WORK_TYPE_LABEL} value={v.work_type ?? "full_time"} onValueChange={(x) => set("work_type", x ?? "full_time")}>
                <SelectTrigger className="w-full" aria-label="Hình thức làm việc"><SelectValue /></SelectTrigger>
                <SelectContent>{Object.entries(WORK_TYPE_LABEL).map(([k, l]) => <SelectItem key={k} value={k}>{l}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div className="grid gap-1.5"><Label>Địa điểm</Label><Input value={v.location ?? ""} onChange={(e) => set("location", e.target.value)} /></div>
            <div className="grid gap-1.5"><Label>Lương từ (triệu/tháng)</Label>
              <Input type="number" min={0} value={v.salary_min ?? ""} onChange={(e) => set("salary_min", num(e.target.value))} /></div>
            <div className="grid gap-1.5"><Label>Lương đến (triệu/tháng)</Label>
              <Input type="number" min={0} value={v.salary_max ?? ""} onChange={(e) => set("salary_max", num(e.target.value))} /></div>
            <div className="grid gap-1.5"><Label htmlFor="job-deadline">Hạn nộp hồ sơ</Label>
              <Input id="job-deadline" type="date" min={new Date().toISOString().slice(0, 10)} value={v.deadline ?? ""}
                onChange={(e) => set("deadline", e.target.value || null)} />
              <span className="text-xs text-muted-foreground">Quá hạn hệ thống tự đóng tin và báo cho bạn</span></div>
            <div className="grid gap-1.5"><Label htmlFor="job-auto">Sàng lọc sơ bộ tự động (%)</Label>
              <Input id="job-auto" type="number" min={30} max={100} placeholder="Để trống = tắt"
                value={v.auto_review_min == null ? "" : Math.round(v.auto_review_min * 100)}
                onChange={(e) => set("auto_review_min", e.target.value === "" ? null : Math.min(100, Math.max(30, Number(e.target.value))) / 100)} />
              <span className="text-xs text-muted-foreground">Hồ sơ đạt từ mức này tự chuyển “Đang xem xét”; hệ thống không tự từ chối ai</span></div>
          </div>
          <div className="grid gap-1.5"><Label>Kỹ năng yêu cầu (cách nhau bởi dấu phẩy)</Label>
            <Input value={v.skills.join(", ")} onChange={(e) => set("skills", e.target.value.split(",").map((s) => s.trim()).filter(Boolean))} /></div>
          <div className="grid gap-1.5"><Label>Yêu cầu ứng viên</Label><Textarea rows={4} value={v.requirements} onChange={(e) => set("requirements", e.target.value)} /></div>
          <div className="grid gap-1.5"><Label>Mô tả công việc</Label><Textarea rows={4} value={v.description} onChange={(e) => set("description", e.target.value)} /></div>
          {check.data && <JobCheckPanel r={check.data} skills={v.skills} category={v.category}
            onAddSkill={(x) => set("skills", [...v.skills, x])} onCategory={(c) => set("category", c)} />}
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="outline" disabled={check.isPending || v.title.trim().length < 2} onClick={() => check.mutate()}>
              {check.isPending ? <LoaderCircle className="animate-spin" /> : <ShieldCheck />}{check.data ? "Kiểm tra lại" : "Kiểm tra tin"}
            </Button>
            <Button type="submit" disabled={save.isPending}>{reopen ? "Lưu và mở lại tin" : "Lưu"}</Button>
            {!check.data && <span className="text-xs text-muted-foreground">Kiểm tra câu chữ phân biệt đối xử, so với tin tương tự trước khi đăng</span>}
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}

// ---------------- Ứng viên của một tin, đã xếp hạng (danh sách hoặc bảng Kanban) ----------------
export function ApplicantsPage() {
  const id = Number(useParams().id)
  const qc = useQueryClient()
  const { socket } = useAuth()
  const [sp] = useSearchParams()
  const [view, setView] = useState<"list" | "board" | "talent">(sp.get("view") === "talent" ? "talent" : "list")
  const [filter, setFilter] = useState<string>("all")
  const [picked, setPicked] = useState<number[]>([])
  const [comparing, setComparing] = useState(false)
  const toggle = (appId: number) => setPicked((p) => (p.includes(appId) ? p.filter((x) => x !== appId) : [...p, appId]))
  const pa = usePipeline()
  const bulk = useMutation({
    mutationFn: (s: AppStatus) => api.bulkStatus(picked, s),
    onSuccess: (r, s) => {
      toast.success(`Đã chuyển ${r.updated} hồ sơ sang “${STATUS_LABEL[s]}” · ứng viên được báo ngay${r.skipped ? ` · bỏ qua ${r.skipped} hồ sơ không thể chuyển` : ""}`)
      setPicked([])
      qc.invalidateQueries({ queryKey: ["applicants", id] }); qc.invalidateQueries({ queryKey: ["recruiter-summary"] })
    },
    onError: (e) => toast.error(e.message),
  })
  const job = useQuery({ queryKey: ["job", id], queryFn: () => api.job(id) })
  const apps = useQuery({ queryKey: ["applicants", id], queryFn: () => api.jobApplications(id) })
  useEffect(() => {
    if (!socket) return
    const h = () => qc.invalidateQueries({ queryKey: ["applicants", id] })
    socket.on("new_application", h)
    return () => { socket.off("new_application", h) }
  }, [socket, qc, id])
  return (
    <>
      <Link to="/recruiter/jobs" className="flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"><ArrowLeft className="size-4" />Tin tuyển dụng</Link>
      <PageHeader title={job.data?.title ?? "…"}
        description="Ứng viên xếp theo mức phù hợp do thuật toán tính trên kỹ năng, học vấn, kinh nghiệm, tương đồng nội dung — AI không quyết định tuyển hay loại."
        actions={<>
          <Button variant="outline" size="sm" className="h-9" disabled={!apps.data?.length}
            onClick={() => api.exportApplicants(id).catch((e) => toast.error(e.message))}><Download />Xuất CSV</Button>
          <div className="flex rounded-lg border bg-background p-0.5">
            <Button size="sm" variant={view === "list" ? "secondary" : "ghost"} onClick={() => setView("list")}><List />Danh sách</Button>
            <Button size="sm" variant={view === "board" ? "secondary" : "ghost"} onClick={() => setView("board")}><KanbanSquare />Kanban</Button>
            <Button size="sm" variant={view === "talent" ? "secondary" : "ghost"} onClick={() => setView("talent")}
              title="Ứng viên đã cho phép tìm thấy hồ sơ, chưa nộp vào tin này"><UserSearch />Ứng viên tiềm năng</Button>
          </div>
        </>} />
      {job.data && <JobSummary job={job.data} apps={apps.data ?? []} />}
      {view === "talent" && job.data && <TalentPool job={job.data} />}
      {view !== "talent" && <div className="flex items-start gap-2 rounded-lg border border-blue-100 bg-blue-50/60 p-3 text-sm text-blue-900">
        <EyeOff className="mt-0.5 size-4 shrink-0" />
        Hồ sơ được ẩn danh khi sàng lọc để giảm thiên kiến. Họ tên và email ứng viên hiện khi bạn chuyển hồ sơ sang “Phỏng vấn”.
      </div>}
      {view !== "talent" && apps.isLoading && <Loading />}
      {view !== "talent" && apps.data?.length === 0 && <EmptyState icon={Users} title="Chưa có ứng viên" description="Ứng viên mới sẽ hiện ở đây ngay khi nộp hồ sơ." />}
      {!!apps.data?.length && view === "list" && (
        <>
          <div className="flex flex-wrap gap-2">
            {(["all", ...STATUS_ORDER] as const).map((k) => {
              const n = k === "all" ? apps.data.length : apps.data.filter((a) => a.status === k).length
              if (k !== "all" && !n) return null
              return (
                <button key={k} type="button" onClick={() => setFilter(k)}
                  className={cn("flex items-center gap-2 rounded-full border px-3 py-1 text-sm transition-colors",
                    filter === k ? "border-primary bg-primary text-primary-foreground" : "bg-background hover:border-primary/50")}>
                  {k === "all" ? "Tất cả" : STATUS_LABEL[k]}<span className={cn("rounded-full px-1.5 text-xs tabular-nums", filter === k ? "bg-white/20" : "bg-muted")}>{n}</span>
                </button>
              )
            })}
          </div>
          <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
            <span>Chọn nhanh:</span>
            <Button size="sm" variant="outline" className="h-7" onClick={() => setPicked(apps.data.filter((a) => filter === "all" || a.status === filter).map((a) => a.id))}>
              Tất cả đang hiện</Button>
            <Button size="sm" variant="outline" className="h-7" onClick={() => setPicked(apps.data.filter((a) => (filter === "all" || a.status === filter) && (a.score ?? 0) >= 0.7).map((a) => a.id))}>
              Điểm từ 70%</Button>
            <Button size="sm" variant="outline" className="h-7" onClick={() => setPicked(apps.data.filter((a) => a.status === "submitted").map((a) => a.id))}>
              Hồ sơ mới (Đã nộp)</Button>
          </div>
          <div className="grid gap-3">
            {apps.data.map((a, i) => (filter === "all" || a.status === filter) &&
              <ApplicantRow key={a.id} a={a} rank={i + 1} onAct={(k) => pa.act(a, k)} busy={pa.busy} selected={picked.includes(a.id)} onToggle={() => toggle(a.id)} />)}
          </div>
          {picked.length > 0 && (
            <div className="sticky bottom-4 z-10 mx-auto flex w-fit flex-wrap items-center gap-3 rounded-full border bg-background/95 px-4 py-2 shadow-lg backdrop-blur">
              <span className="text-sm">Đã chọn <b>{picked.length}</b> hồ sơ</span>
              <Button size="sm" variant="outline" disabled={bulk.isPending} onClick={() => bulk.mutate("reviewing")}
                title="Hồ sơ “Đã nộp” hoặc đã từ chối chuyển sang “Đang xem xét”"><Eye />Xem xét</Button>
              <Button size="sm" variant="outline" className="text-rose-700 hover:bg-rose-50" onClick={() => { pa.bulkReject(picked, job.data?.title ?? ""); setPicked([]) }}>
                <CircleX />Từ chối kèm thư…</Button>
              <Button size="sm" variant="outline" disabled={picked.length < 2 || picked.length > 3} onClick={() => setComparing(true)}
                title="So sánh 2–3 hồ sơ"><Columns3 />So sánh</Button>
              <Button size="sm" variant="ghost" onClick={() => setPicked([])}>Bỏ chọn</Button>
            </div>
          )}
          <CompareDialog open={comparing} onClose={() => setComparing(false)} job={job.data}
            items={apps.data.map((a, i) => ({ a, rank: i + 1 })).filter((x) => picked.includes(x.a.id))} />
        </>
      )}
      {!!apps.data?.length && view === "board" && <Board apps={apps.data} onDrop={pa.dropTo} onAct={pa.act} />}
      {pa.dialogs}
    </>
  )
}

// tóm tắt tin: yêu cầu + số liệu hồ sơ
function JobSummary({ job, apps }: { job: Job; apps: RecruiterApplication[] }) {
  const scores = apps.map((a) => a.score).filter((x): x is number => x != null)
  const avg = scores.length ? scores.reduce((x, y) => x + y, 0) / scores.length : null
  const strong = scores.filter((x) => x >= 0.7).length
  const Icon = categoryIcon(job.category)
  return (
    <Card>
      <CardContent className="grid gap-4 lg:grid-cols-[1fr_auto] lg:items-center">
        <div className="flex items-start gap-3">
          <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-primary/10 text-primary"><Icon className="size-5" /></span>
          <div className="grid min-w-0 gap-1.5">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5 text-sm text-muted-foreground">
              <span>{categoryName(job.category)}</span>
              {job.location && <span className="inline-flex items-center gap-1"><MapPin className="size-3.5" />{titleCase(job.location)}</span>}
              <span className="inline-flex items-center gap-1"><Wallet className="size-3.5" />{salary(job.salary_min, job.salary_max)}</span>
              <span>{EDU_LABEL[job.edu_min] ?? job.edu_min} · {job.exp_months ? `${months(job.exp_months)} kinh nghiệm` : "không yêu cầu kinh nghiệm"}</span>
            </div>
            <div className="flex flex-wrap gap-1">
              {job.skills.slice(0, 12).map((k) => <Badge key={k} variant="secondary">{k}</Badge>)}
              {job.skills.length > 12 && <Badge variant="outline">+{job.skills.length - 12}</Badge>}
            </div>
          </div>
        </div>
        <div className="grid grid-cols-3 gap-2 text-center lg:w-80">
          {[["Hồ sơ", String(apps.length)], ["Điểm TB", avg != null ? pct(avg) : "—"], ["Phù hợp ≥70%", String(strong)]].map(([l, v]) => (
            <div key={l} className="rounded-lg bg-muted/50 p-2"><div className="text-xl font-semibold tabular-nums">{v}</div><div className="text-[11px] text-muted-foreground">{l}</div></div>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}

const MEDAL = ["bg-amber-400 text-amber-950", "bg-slate-300 text-slate-800", "bg-orange-300 text-orange-950"]

function ApplicantRow({ a, rank, onAct, busy, selected, onToggle }: {
  a: RecruiterApplication; rank: number; onAct: Parameters<typeof NextActions>[0]["onAct"]; busy?: boolean; selected: boolean; onToggle: () => void
}) {
  const b = a.score_breakdown
  return (
    <Card className={cn("transition-shadow hover:shadow-md", rank <= 3 && "border-amber-200/70", selected && "ring-2 ring-primary")}>
      <CardContent className="flex flex-wrap items-center gap-4">
        <input type="checkbox" className="size-4 accent-primary" checked={selected} onChange={onToggle}
          aria-label={`Chọn ứng viên #${a.id}`} title="Chọn để so sánh hoặc chuyển trạng thái hàng loạt" />
        <span className={cn("grid size-8 shrink-0 place-items-center rounded-full text-sm font-semibold", MEDAL[rank - 1] ?? "bg-muted")}>
          {rank <= 3 ? <Trophy className="size-4" /> : `#${rank}`}
        </span>
        <ScoreRing value={a.score} />
        <div className="grid min-w-0 flex-1 basis-72 gap-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Link to={`/recruiter/applications/${a.id}`} className="font-medium hover:text-primary">#{rank} · Ứng viên ẩn danh #{a.id}</Link>
            <span className="text-xs text-muted-foreground">nộp {timeAgo(a.created_at)}</span>
            <StatusBadge status={a.status} />
            {a.interview_at && <Badge className="bg-violet-50 text-violet-700"><CalendarClock />{fmtDateTime(a.interview_at)}</Badge>}
            {a.interview_at && a.interview_response === "reschedule" && <ResponseBadge r="reschedule" />}
            {a.interview_at && a.interview_response === "confirmed" && <ResponseBadge r="confirmed" />}
            {a.rounds > 0 && <span className="text-xs text-muted-foreground">{a.rounds} vòng PV</span>}
            <Stars value={a.rating} />
            {a.status === "offered" && a.offer_deadline && <Badge className="bg-amber-50 text-amber-700"><Clock />trả lời trước {fmtDate(a.offer_deadline)}</Badge>}
            {a.offer_response === "accepted" && <Badge className="bg-emerald-50 text-emerald-700"><CircleCheck />Ứng viên đã nhận lời</Badge>}
            {a.offer_response === "declined" && <Badge className="bg-red-50 text-red-700"><CircleX />Ứng viên từ chối lời mời</Badge>}
          </div>
          {b && (
            <>
              <div className="flex flex-wrap gap-x-4 gap-y-1">
                {Object.entries(b.parts).map(([k, v]) => (
                  <div key={k} className="flex items-center gap-1.5 text-xs text-muted-foreground" title={`${PART_LABEL[k] ?? k}: ${v == null ? "—" : pct(v)}`}>
                    <span>{PART_LABEL[k] ?? k}</span>
                    <span className="h-1.5 w-12 overflow-hidden rounded-full bg-muted"><span className="block h-full rounded-full bg-primary" style={{ width: v == null ? 0 : pct(v) }} /></span>
                  </div>
                ))}
              </div>
              <div className="flex flex-wrap gap-1">
                {b.matched_skills.slice(0, 8).map((s) => <Badge key={s} className="bg-emerald-50 text-emerald-700"><CircleCheck />{s}</Badge>)}
                {b.missing_skills.slice(0, 5).map((s) => <Badge key={s} variant="outline" className="text-muted-foreground"><CircleX />{s}</Badge>)}
              </div>
            </>
          )}
        </div>
        <div className="flex items-center gap-2">
          <NextActions app={a} onAct={onAct} compact busy={busy} />
          <Link to={`/recruiter/applications/${a.id}`} className={buttonVariants({ variant: "ghost", size: "sm" })}>Chi tiết</Link>
        </div>
      </CardContent>
    </Card>
  )
}

function Board({ apps, onDrop, onAct }: {
  apps: RecruiterApplication[]; onDrop: (a: RecruiterApplication, s: AppStatus) => void; onAct: ReturnType<typeof usePipeline>["act"]
}) {
  const [dragId, setDragId] = useState<number | null>(null)
  const [over, setOver] = useState<string | null>(null)
  const rank = new Map(apps.map((a, i) => [a.id, i + 1]))
  return (
    // 6 cột vừa màn laptop (>=150px/cột); màn nhỏ cuộn ngang. Kéo thả chỉ sang bước hợp lệ và mở đúng hộp thoại
    // (hẹn lịch, gửi lời mời, từ chối kèm thư); mỗi thẻ có nút thao tác — không bắt buộc kéo thả
    <div className="grid grid-flow-col auto-cols-[minmax(150px,1fr)] gap-2 overflow-x-auto pb-2">
      {STATUS_ORDER.map((st) => {
        const col = apps.filter((a) => a.status === st)
        return (
          <div key={st} className={cn("grid content-start gap-2 rounded-xl bg-muted/60 p-2 transition-colors", over === st && "bg-primary/10")}
            onDragOver={(e) => { e.preventDefault(); setOver(st) }} onDragLeave={() => setOver(null)}
            onDrop={() => { const a = apps.find((x) => x.id === dragId); if (a) onDrop(a, st); setDragId(null); setOver(null) }}>
            <div className="flex items-center justify-between px-1 py-1">
              <span className="flex items-center gap-2"><span className={cn("size-2.5 rounded-full", STATUS_BAR[st])} /><StatusBadge status={st} /></span>
              <span className="text-xs text-muted-foreground">{col.length}</span>
            </div>
            {col.map((a) => (
              <div key={a.id} draggable onDragStart={() => setDragId(a.id)}
                className="grid min-w-0 cursor-grab gap-2 rounded-lg border bg-background p-2.5 shadow-xs transition-shadow hover:shadow-md active:cursor-grabbing">
                <div className="flex min-w-0 items-center gap-2">
                  <ScoreRing value={a.score} size={36} stroke={4} />
                  <Link to={`/recruiter/applications/${a.id}`} className="min-w-0 text-sm font-medium hover:text-primary">#{rank.get(a.id)} · Ứng viên #{a.id}</Link>
                </div>
                <div className="flex flex-wrap gap-1">{a.score_breakdown?.matched_skills.slice(0, 3).map((s) => <Badge key={s} variant="secondary" className="max-w-full truncate">{s}</Badge>)}</div>
                {(a.interview_at || a.rating != null) && (
                  <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-muted-foreground">
                    {a.interview_at && <span className="flex items-center gap-1"><CalendarClock className="size-3" />{fmtDate(a.interview_at)} {fmtTime(a.interview_at)}</span>}
                    {a.interview_response === "reschedule" && <span className="font-medium text-amber-700">xin đổi lịch</span>}
                    <Stars value={a.rating} />
                  </div>
                )}
                <NextActions app={a} onAct={(k) => onAct(a, k)} compact />
              </div>
            ))}
            {col.length === 0 && <p className="px-1 py-4 text-center text-xs text-muted-foreground">Kéo thả hồ sơ vào đây</p>}
          </div>
        )
      })}
    </div>
  )
}

// ---------------- Hồ sơ chi tiết một ứng viên ----------------
export function ApplicantDetailPage() {
  const id = Number(useParams().id)
  const qc = useQueryClient()
  const d = useQuery({ queryKey: ["applicant", id], queryFn: () => api.applicantDetail(id) })
  const tl = useQuery({ queryKey: ["timeline", id], queryFn: () => api.timeline(id) })
  const pa = usePipeline()
  const [note, setNote] = useState("")
  useEffect(() => { setNote(d.data?.application.note ?? "") }, [d.data?.application.note])
  const upd = useMutation({
    mutationFn: (b: { note: string }) => api.updateApplication(id, b),
    onSuccess: () => {
      toast.success("Đã lưu ghi chú")
      qc.invalidateQueries({ queryKey: ["applicant", id] })
      qc.invalidateQueries({ queryKey: ["recruiter-summary"] })
    },
    onError: (e) => toast.error(e.message),
  })
  if (d.isLoading) return <Loading />
  if (!d.data) return <EmptyState title="Không tìm thấy hồ sơ" />
  const { application: a, job, parsed: p } = d.data
  const b = a.score_breakdown
  return (
    <>
      <Link to={`/recruiter/jobs/${job.id}`} className="flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" />Ứng viên của “{job.title}”
      </Link>
      <Card>
        <CardContent className="flex flex-wrap items-center gap-6">
          <ScoreRing value={a.score} size={96} stroke={8} />
          <div className="grid flex-1 gap-1">
            <h1 className="text-2xl font-semibold tracking-tight">{d.data.contact?.full_name ?? `Ứng viên ẩn danh #${a.id}`}</h1>
            <p className="text-muted-foreground">Ứng tuyển “{job.title}” · {timeAgo(a.created_at)} · xếp hạng #{d.data.rank}/{d.data.total_applicants}</p>
            <div className="flex flex-wrap items-center gap-2"><StatusBadge status={a.status} /><Stars value={a.rating} />
              {a.status === "rejected" && a.reject_reason && <span className="text-xs text-muted-foreground">Lý do (nội bộ): {REJECT_LABEL[a.reject_reason]}</span>}
              {p?.title && <span className="text-sm text-muted-foreground">Chức danh trong CV: {p.title}</span>}</div>
          </div>
        </CardContent>
        <CardContent className="grid gap-4 border-t pt-4">
          <PipelineSteps status={a.status} />
          <NextActions app={a} onAct={(k) => pa.act(a, k)} busy={pa.busy} />
        </CardContent>
      </Card>
      {pa.dialogs}
      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <div className="grid content-start gap-6">
          {b && (
            <Card>
              <CardHeader><CardTitle>Vì sao có điểm này?</CardTitle><CardDescription>Điểm thành phần (0–100%) do thuật toán so khớp tính — không phải LLM chấm</CardDescription></CardHeader>
              <CardContent className="grid gap-4">
                <div className="grid gap-3">
                  {Object.entries(b.parts).map(([k, v]) => (
                    <div key={k} className="grid gap-1">
                      <div className="flex justify-between text-sm"><span>{PART_LABEL[k] ?? k}</span><span className="tabular-nums">{v == null ? "—" : pct(v)}</span></div>
                      <div className="h-2 rounded-full bg-muted"><div className="h-2 rounded-full bg-primary" style={{ width: v == null ? 0 : pct(v) }} /></div>
                    </div>
                  ))}
                </div>
                <ul className="grid gap-1 text-sm text-muted-foreground">{b.reasons.map((r) => <li key={r}>• {r}</li>)}</ul>
                <div className="grid gap-2 sm:grid-cols-2">
                  <div className="grid content-start gap-1"><span className="text-xs font-medium text-muted-foreground">Kỹ năng khớp ({b.matched_skills.length})</span>
                    <div className="flex flex-wrap gap-1">{b.matched_skills.map((s) => <Badge key={s} className="bg-emerald-50 text-emerald-700">{s}</Badge>)}</div></div>
                  <div className="grid content-start gap-1"><span className="text-xs font-medium text-muted-foreground">Còn thiếu ({b.missing_skills.length})</span>
                    <div className="flex flex-wrap gap-1">{b.missing_skills.map((s) => <Badge key={s} variant="outline" className="text-muted-foreground">{s}</Badge>)}</div></div>
                </div>
              </CardContent>
            </Card>
          )}
          <Card>
            <CardHeader><CardTitle>Nội dung CV (đã ẩn danh)</CardTitle>
              <CardDescription>Họ tên, email, SĐT, địa chỉ, ngày sinh… đã được thay bằng nhãn như [NAME], [EMAIL]</CardDescription></CardHeader>
            <CardContent>
              <pre className="max-h-[480px] overflow-y-auto rounded-lg bg-muted/60 p-4 font-sans text-sm leading-relaxed whitespace-pre-wrap">{d.data.cv_text ?? "—"}</pre>
            </CardContent>
          </Card>
        </div>
        <div className="grid content-start gap-6">
          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><UserRound className="size-4" />Liên hệ</CardTitle></CardHeader>
            <CardContent className="text-sm">
              {d.data.contact ? (
                <div className="grid gap-1">
                  <span className="font-medium">{d.data.contact.full_name}</span>
                  <a href={`mailto:${d.data.contact.email}`} className="flex items-center gap-1 text-primary hover:underline"><Mail className="size-3.5" />{d.data.contact.email}</a>
                  {d.data.contact.phone
                    ? <a href={`tel:${d.data.contact.phone.replace(/[^0-9+]/g, "")}`} className="flex items-center gap-1 text-primary hover:underline"><Phone className="size-3.5" />{d.data.contact.phone}</a>
                    : <span className="text-xs text-muted-foreground">Ứng viên chưa thêm số điện thoại</span>}
                </div>
              ) : (
                <div className="grid gap-2 text-muted-foreground">
                  <p className="flex gap-2"><EyeOff className="mt-0.5 size-4 shrink-0" />Thông tin liên hệ được ẩn trong giai đoạn sàng lọc.</p>
                  {["submitted", "reviewing"].includes(a.status) && <Button size="sm" onClick={() => pa.act(a, "schedule")}><CalendarClock />Mời phỏng vấn</Button>}
                </div>
              )}
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="flex items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2"><CalendarClock className="size-4" />Phỏng vấn</CardTitle>
              {["submitted", "reviewing", "interview"].includes(a.status) && (
                <Button size="xs" variant="outline" disabled={!!a.interview_at && new Date(a.interview_at) > new Date()}
                  title={a.interview_at ? "Vòng hiện tại chưa diễn ra" : undefined} onClick={() => pa.act(a, "schedule")}>
                  <Plus />{a.rounds ? "Vòng tiếp theo" : "Hẹn phỏng vấn"}</Button>
              )}
            </CardHeader>
            <CardContent>
              <InterviewRounds app={a} interviews={tl.data?.interviews ?? []} onAct={(k, iv) => pa.act(a, k, iv)} />
            </CardContent>
          </Card>
          {a.offered_at && (
            <Card>
              <CardHeader><CardTitle className="flex items-center gap-2"><FileSignature className="size-4" />Lời mời nhận việc</CardTitle>
                <CardDescription>Gửi {fmtDate(a.offered_at)}</CardDescription></CardHeader>
              <CardContent className="grid gap-1.5 text-sm">
                <p><span className="text-muted-foreground">Mức lương:</span> {a.offer_salary != null ? `${a.offer_salary} triệu/tháng` : "—"}</p>
                <p><span className="text-muted-foreground">Ngày bắt đầu:</span> {a.offer_start ? fmtDate(a.offer_start) : "—"}</p>
                <p><span className="text-muted-foreground">Hạn trả lời:</span> {a.offer_deadline ? fmtDate(a.offer_deadline) : "—"}
                  {a.status === "offered" && (daysLeft(a.offer_deadline) ?? 0) < 0 && <Badge className="ml-2 bg-rose-50 text-rose-700">Quá hạn</Badge>}</p>
                {a.offer_response && <p className="font-medium">{a.offer_response === "accepted" ? "Ứng viên đã nhận lời" : "Ứng viên đã từ chối"}</p>}
              </CardContent>
            </Card>
          )}
          <Card>
            <CardHeader><CardTitle>Thông tin trích xuất</CardTitle>
              <CardDescription>{d.data.parse_method === "llm" ? "Trích xuất bằng AI, mỗi thông tin có trích dẫn từ CV" : "Trích xuất bằng bộ quy tắc"}</CardDescription></CardHeader>
            <CardContent className="grid gap-2 text-sm">
              <p><span className="text-muted-foreground">Học vấn:</span> {EDU_LABEL[p?.education_level ?? ""] ?? "—"}</p>
              <p><span className="text-muted-foreground">Kinh nghiệm:</span> {months(p?.total_experience_months ?? 0)}</p>
              {!!p?.languages.length && <p><span className="text-muted-foreground">Ngoại ngữ:</span> {p.languages.join(", ")}</p>}
              {!!p?.soft_skills.length && <p><span className="text-muted-foreground">Kỹ năng mềm:</span> {p.soft_skills.join(", ")}</p>}
              {!!d.data.category_suggestions?.length && (
                <p><span className="text-muted-foreground">Nhóm ngành phù hợp:</span> {d.data.category_suggestions.map((c) => categoryName(c.category)).join(", ")}</p>
              )}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Ghi chú nội bộ</CardTitle><CardDescription>Chỉ công ty bạn thấy</CardDescription></CardHeader>
            <CardContent className="grid gap-2">
              <Textarea rows={4} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Nhận xét sau khi xem hồ sơ, lịch phỏng vấn…" />
              <Button size="sm" variant="outline" className="w-fit" disabled={upd.isPending} onClick={() => upd.mutate({ note })}>Lưu ghi chú</Button>
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><History className="size-4" />Lịch sử hồ sơ</CardTitle>
              <CardDescription>Mọi bước xử lý; dòng “nội bộ” ứng viên không thấy</CardDescription></CardHeader>
            <CardContent><TimelineList events={tl.data?.events ?? []} view="recruiter" /></CardContent>
          </Card>
          <p className="flex gap-2 text-xs text-muted-foreground"><Info className="size-3.5 shrink-0" />Điểm chỉ mang tính hỗ trợ sàng lọc. Hệ thống không tự loại hay tuyển ứng viên.</p>
        </div>
      </div>
    </>
  )
}

// ---------------- So sánh 2–3 ứng viên (vẫn ẩn danh) — chỉ đặt cạnh nhau kết quả thuật toán, NTD tự quyết định ----------------
function CompareDialog({ open, onClose, job, items }: {
  open: boolean; onClose: () => void; job?: Job; items: { a: RecruiterApplication; rank: number }[]
}) {
  const bs = items.map((x) => x.a.score_breakdown)
  // tô xanh giá trị tốt nhất của mỗi dòng (so theo giá trị đang hiển thị; bằng nhau cùng tô; tất cả bằng nhau thì không tô)
  const row = (label: string, vals: (number | null | undefined)[], show: (v: number) => string) => {
    const v = vals.filter((x): x is number => x != null)
    const top = v.length ? show(Math.max(...v)) : null
    const differ = new Set(v.map(show)).size > 1
    return (
      <tr key={label} className="border-t">
        <th className="py-2 pr-3 text-left font-normal text-muted-foreground">{label}</th>
        {vals.map((x, i) => (
          <td key={i} className={cn("px-3 py-2 tabular-nums", x != null && differ && show(x) === top && "font-semibold text-emerald-700")}>{x == null ? "—" : show(x)}</td>
        ))}
      </tr>
    )
  }
  const matched = bs.map((b) => new Set(b?.matched_skills ?? []))
  const only = matched.map((m, i) => [...m].filter((s) => matched.every((o, j) => j === i || !o.has(s))))
  const common = [...(matched[0] ?? [])].filter((s) => matched.every((m) => m.has(s)))
  const nSkills = job?.skills.length ?? 0
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-4xl">
        <DialogHeader><DialogTitle>So sánh ứng viên{job ? ` · ${job.title}` : ""}</DialogTitle></DialogHeader>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] text-sm">
            <thead>
              <tr>
                <th className="w-44" />
                {items.map(({ a, rank }) => (
                  <th key={a.id} className="px-3 pb-3 text-left align-bottom">
                    <div className="flex items-center gap-2">
                      <ScoreRing value={a.score} size={44} stroke={5} />
                      <div className="grid">
                        <Link to={`/recruiter/applications/${a.id}`} className="font-semibold hover:text-primary">Ứng viên #{a.id}</Link>
                        <span className="text-xs font-normal text-muted-foreground">hạng {rank} · <StatusBadge status={a.status} /></span>
                      </div>
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {row("Điểm phù hợp", items.map((x) => x.a.score), pct)}
              {items.some((x) => x.a.rating != null) && row("Đánh giá phỏng vấn (người chấm)", items.map((x) => x.a.rating), (v) => `${v.toFixed(1)}/5`)}
              {Object.keys(PART_LABEL).map((k) => row(`Điểm ${PART_LABEL[k].toLowerCase()}`, bs.map((b) => b?.parts[k]), pct))}
              {row(`Kỹ năng đáp ứng${nSkills ? ` (/${nSkills})` : ""}`, bs.map((b) => b?.matched_skills.length), String)}
              {row("Thời gian kinh nghiệm", bs.map((b) => b?.cv_experience_months), (v) => months(v))}
              <tr className="border-t">
                <th className="py-2 pr-3 text-left font-normal text-muted-foreground">Học vấn</th>
                {bs.map((b, i) => <td key={i} className="px-3 py-2">{EDU_LABEL[b?.cv_education ?? ""] ?? "chưa rõ"}</td>)}
              </tr>
              <tr className="border-t align-top">
                <th className="py-2 pr-3 text-left font-normal text-muted-foreground">Kỹ năng chỉ người này có</th>
                {only.map((o, i) => (
                  <td key={i} className="px-3 py-2"><div className="flex flex-wrap gap-1">
                    {o.length ? o.map((s) => <Badge key={s} className="bg-emerald-50 text-emerald-700">{s}</Badge>) : <span className="text-muted-foreground">—</span>}
                  </div></td>
                ))}
              </tr>
              <tr className="border-t align-top">
                <th className="py-2 pr-3 text-left font-normal text-muted-foreground">Còn thiếu</th>
                {bs.map((b, i) => (
                  <td key={i} className="px-3 py-2"><div className="flex flex-wrap gap-1">
                    {b?.missing_skills.length ? b.missing_skills.slice(0, 8).map((s) => <Badge key={s} variant="outline" className="text-muted-foreground">{s}</Badge>)
                      : <span className="text-muted-foreground">—</span>}
                  </div></td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
        {common.length > 0 && <p className="text-sm text-muted-foreground">Kỹ năng cả {items.length} ứng viên đều có: {common.join(", ")}</p>}
        <p className="flex items-start gap-2 rounded-lg bg-muted/50 p-3 text-xs text-muted-foreground">
          <Info className="mt-0.5 size-3.5 shrink-0" />
          Bảng đặt cạnh nhau kết quả thuật toán so khớp trên hồ sơ đã ẩn danh (và đánh giá phỏng vấn của người chấm, nếu có); giá trị tốt nhất ở mỗi dòng được tô xanh. Quyết định thuộc về nhà tuyển dụng.
        </p>
      </DialogContent>
    </Dialog>
  )
}
