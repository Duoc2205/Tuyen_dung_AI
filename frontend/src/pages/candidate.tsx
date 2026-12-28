import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  ArrowLeft, ArrowRight, Bookmark, Bot, BriefcaseBusiness, CalendarClock, CalendarDays, Check, ChevronDown, ChevronRight, Circle, CircleCheck, CircleX, Clock, Download, Globe,
  FileImage, FileText, FileUp, FolderOpen, GraduationCap, History, Layers, Lightbulb, ListChecks, LoaderCircle, MailOpen, MapPin, ScanSearch, Search, Send, ShieldCheck,
  SlidersHorizontal, PartyPopper, Sparkles, Target, Trash2, TrendingUp, TriangleAlert, Undo2, UserRound, Wallet, X, type LucideIcon,
} from "lucide-react"
import { useEffect, useRef, useState, type DragEvent, type ReactNode } from "react"
import { openChat } from "@/components/ChatWidget"
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom"
import { toast } from "sonner"

import {
  Chips, CompanyLogo, ConfirmButton, EmptyState, ExternalApply, JobCard, JobTags, Loading, PageHeader, ScoreRing, StatCard, StatusBadge, categoryIcon, employerName, useTitle,
} from "@/components/common"
import { Badge } from "@/components/ui/badge"
import { Button, buttonVariants } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Progress } from "@/components/ui/progress"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { ResponseBadge, TimelineList, Where } from "@/components/pipeline"
import { Textarea } from "@/components/ui/textarea"
import { api, type Application, type CV, type ExternalSearch, type Interview, type Job, type JobMatch, type JobQuery, type MatchFilter, type MyInvitation, type ParsedCV, type ScoreBreakdown } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import {
  EDU_LABEL, MODE_LABEL, PARSE_LABEL, SOURCE_HOME, SOURCE_LABEL, STATUS_LABEL, STATUS_STYLE, WORK_TYPE_LABEL, categoryName, daysLeft, fmtDate, fmtDateTime, months, pct, salary as salaryText, timeAgo, titleCase,
} from "@/lib/labels"
import { cn } from "@/lib/utils"

const latestDoneCV = (cvs?: CV[]) => cvs?.find((c) => c.parse_status === "done")

// ---------------- Lời mời ứng tuyển (NTD tìm thấy hồ sơ ẩn danh) ----------------
function useInvitations(enabled = true) {
  return useQuery({ queryKey: ["invitations"], queryFn: api.myInvitations, enabled })
}

function useDeclineInvitation() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: api.declineInvitation,
    onSuccess: () => { toast.success("Đã báo không quan tâm"); qc.invalidateQueries({ queryKey: ["invitations"] }) },
    onError: (e) => toast.error(e.message),
  })
}

function InvitationNote({ inv }: { inv: MyInvitation }) {
  const decline = useDeclineInvitation()
  return (
    <div className="grid gap-2 rounded-lg border border-sky-200 bg-sky-50/70 p-3 text-sm text-sky-900" data-testid="invitation-note">
      <span className="flex items-center gap-2 font-medium"><MailOpen className="size-4" />
        {inv.company_name ?? "Nhà tuyển dụng"} đã mời bạn ứng tuyển vị trí này · {timeAgo(inv.created_at)}</span>
      {inv.message && <p className="whitespace-pre-line">“{inv.message}”</p>}
      <span className="text-xs text-sky-800/80">Nhà tuyển dụng chỉ thấy hồ sơ ẩn danh của bạn. Nộp hồ sơ hay không là do bạn quyết định.</span>
      <Button size="sm" variant="outline" className="w-fit" disabled={decline.isPending} onClick={() => decline.mutate(inv.id)}>
        <X />Không quan tâm</Button>
    </div>
  )
}

const INVITE_TEXT = { sent: "Chờ bạn quyết định", applied: "Bạn đã nộp hồ sơ", declined: "Bạn đã báo không quan tâm" }

function InvitationsCard() {
  const q = useInvitations()
  const decline = useDeclineInvitation()
  const [all, setAll] = useState(false)
  const list = (q.data ?? []).filter((i) => all || (i.status === "sent" && i.job_open))
  if (!q.data?.length) return null
  return (
    <Card data-testid="invitations">
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><MailOpen className="size-5 text-primary" />Lời mời ứng tuyển</CardTitle>
        <CardDescription>Nhà tuyển dụng tìm thấy hồ sơ ẩn danh của bạn (bạn đã cho phép trong Hồ sơ cá nhân) và mời bạn nộp hồ sơ.
          {" "}<button type="button" className="text-primary hover:underline" onClick={() => setAll(!all)}>{all ? "Chỉ hiện lời mời đang chờ" : `Xem tất cả (${q.data.length})`}</button></CardDescription>
      </CardHeader>
      <CardContent className="grid gap-2">
        {list.length === 0 && <p className="text-sm text-muted-foreground">Không có lời mời nào đang chờ.</p>}
        {list.map((i) => (
          <div key={i.id} className="flex flex-wrap items-center gap-3 rounded-lg border p-3 text-sm">
            <ScoreRing value={i.score} size={44} stroke={5} />
            <div className="grid min-w-0 flex-1 basis-60 gap-0.5">
              <Link to={`/jobs/${i.job_id}`} className="font-medium hover:text-primary">{i.job_title}</Link>
              <span className="text-xs text-muted-foreground">{i.company_name ?? "Nhà tuyển dụng"}{i.location ? ` · ${titleCase(i.location)}` : ""} · {salaryText(i.salary_min, i.salary_max)}
                {" "}· mời {timeAgo(i.created_at)}{i.deadline ? ` · hạn nộp ${fmtDate(i.deadline)}` : ""}</span>
              {i.message && <span className="text-muted-foreground">“{i.message}”</span>}
            </div>
            {i.status === "sent" && i.job_open ? (
              <div className="flex gap-2">
                <Link to={`/jobs/${i.job_id}`} className={buttonVariants({ size: "sm" })}><Send />Xem tin & ứng tuyển</Link>
                <Button size="sm" variant="ghost" disabled={decline.isPending} onClick={() => decline.mutate(i.id)}>Không quan tâm</Button>
              </div>
            ) : <Badge variant="secondary">{i.status === "sent" ? "Tin đã đóng" : INVITE_TEXT[i.status]}</Badge>}
          </div>
        ))}
      </CardContent>
    </Card>
  )
}

// ---------------- Tổng quan ứng viên ----------------
const PIPELINE = ["submitted", "reviewing", "interview", "offered", "hired"] as const

// Việc cần làm của ứng viên: thư mời cần trả lời, lịch phỏng vấn chưa xác nhận / sắp tới, CV phân tích lỗi.
// Chỉ nhắc — mọi quyết định (nhận lời, xác nhận, xin đổi lịch) ứng viên tự làm ở trang "Việc đã ứng tuyển".
type Todo = { key: string; rank: number; icon: LucideIcon; tone: string; text: ReactNode; cta: string; to: string }

function candidateTodo(apps: Application[], cvs: CV[], invites: MyInvitation[]): Todo[] {
  const now = Date.now()
  const out: Todo[] = []
  for (const i of invites) if (i.status === "sent" && i.job_open) out.push({ key: `v${i.id}`, rank: 2, icon: MailOpen,
    tone: "bg-sky-100 text-sky-700", cta: "Xem tin", to: `/jobs/${i.job_id}`,
    text: <>{i.company_name ?? "Nhà tuyển dụng"} mời bạn ứng tuyển <b>{i.job_title}</b> (phù hợp {pct(i.score)}) — bạn tự quyết định có nộp hay không</> })
  for (const a of apps) {
    const to = `/applications?focus=${a.id}`, job = <b>{a.job_title}</b>
    if (a.status === "offered" && !a.offer_response) {
      const left = daysLeft(a.offer_deadline)
      if (left != null && left < 0) out.push({ key: `o${a.id}`, rank: 1, icon: TriangleAlert, tone: "bg-rose-100 text-rose-700", cta: "Xem thư mời", to,
        text: <>Thư mời nhận việc {job} đã quá hạn trả lời ({fmtDate(a.offer_deadline!)}) — liên hệ nhà tuyển dụng nếu bạn vẫn quan tâm</> })
      else out.push({ key: `o${a.id}`, rank: 0, icon: PartyPopper, tone: "bg-emerald-100 text-emerald-700", cta: "Trả lời", to,
        text: <>Trả lời thư mời nhận việc {job}{a.offer_deadline ? <> — hạn {fmtDate(a.offer_deadline)} ({left === 0 ? "hôm nay" : `còn ${left} ngày`})</> : ""}</> })
    }
    if (a.status === "interview" && a.interview_at && new Date(a.interview_at).getTime() > now) {
      const when = <>{fmtDateTime(a.interview_at)}{a.interview_location ? ` · ${a.interview_location}` : ""}</>
      const round = a.rounds > 1 ? ` vòng ${a.rounds}` : ""
      if (!a.interview_response) out.push({ key: `i${a.id}`, rank: 2, icon: CalendarClock, tone: "bg-amber-100 text-amber-800", cta: "Xác nhận", to,
        text: <>Xác nhận lịch phỏng vấn{round} {job}: {when}</> })
      else if (a.interview_response === "reschedule") out.push({ key: `i${a.id}`, rank: 4, icon: Clock, tone: "bg-slate-100 text-slate-700", cta: "Xem", to,
        text: <>Đã xin đổi lịch phỏng vấn {job} — chờ nhà tuyển dụng hẹn lại</> })
      else out.push({ key: `i${a.id}`, rank: 3, icon: CalendarDays, tone: "bg-violet-100 text-violet-700", cta: "Chi tiết", to,
        text: <>Phỏng vấn{round} {job}: {when}</> })
    }
  }
  for (const c of cvs) if (c.parse_status === "failed") out.push({ key: `c${c.id}`, rank: 2, icon: FileText, tone: "bg-rose-100 text-rose-700",
    cta: "Xem CV", to: "/cvs", text: <>CV “{c.filename}” chưa đọc được — thử tải bản PDF/Word rõ nét hơn</> })
  return out.sort((x, y) => x.rank - y.rank)
}

function CandidateTodo({ apps, cvs, invites }: { apps: Application[]; cvs: CV[]; invites: MyInvitation[] }) {
  const items = candidateTodo(apps, cvs, invites)
  if (!items.length) return null
  return (
    <Card data-testid="candidate-todo">
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><ListChecks className="size-5 text-primary" />Việc cần làm</CardTitle>
        <CardDescription>{items.length} việc đang chờ bạn · nhà tuyển dụng được báo ngay khi bạn trả lời</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-2">
        {items.map((t) => (
          <Link key={t.key} to={t.to} className="flex items-center gap-3 rounded-lg border p-2.5 text-sm hover:border-primary/40 hover:bg-muted/40">
            <span className={cn("grid size-8 shrink-0 place-items-center rounded-lg", t.tone)}><t.icon className="size-4" /></span>
            <span className="min-w-0 flex-1">{t.text}</span>
            <span className={buttonVariants({ variant: "outline", size: "sm" })}>{t.cta}</span>
          </Link>
        ))}
      </CardContent>
    </Card>
  )
}

export function CandidateDashboard() {
  const { user } = useAuth()
  const cvs = useQuery({ queryKey: ["cvs"], queryFn: api.myCVs })
  const apps = useQuery({ queryKey: ["applications"], queryFn: api.myApplications })
  const invites = useInvitations()
  const saved = useSavedJobs()
  const cv = latestDoneCV(cvs.data)
  const recs = useQuery({ queryKey: ["match", cv?.id, 10], queryFn: () => api.matchJobs(cv!.id, 10), enabled: !!cv })
  const [applyJob, setApplyJob] = useState<Job | null>(null)
  const count = (s: string[]) => apps.data?.filter((a) => s.includes(a.status)).length ?? 0
  const p = cv?.parsed
  const topCat = cv?.category_suggestions?.[0]
  // kỹ năng còn thiếu lặp lại nhiều nhất trong các việc phù hợp nhất (kết quả thuật toán so khớp, không phải AI chấm)
  const gaps = Object.entries((recs.data ?? []).flatMap((r) => r.breakdown.missing_skills)
    .reduce<Record<string, number>>((m, s) => ({ ...m, [s]: (m[s] ?? 0) + 1 }), {}))
    .sort((x, y) => y[1] - x[1]).slice(0, 8)
  const checklist = [
    { ok: !!cv, label: "Tải CV lên và phân tích xong", to: "/cvs" },
    { ok: (p?.technical_skills.length ?? 0) >= 5, label: "CV nêu từ 5 kỹ năng chuyên môn trở lên", to: "/cvs" },
    { ok: (p?.soft_skills.length ?? 0) > 0, label: "CV có kỹ năng mềm", to: "/cvs" },
    { ok: (p?.languages.length ?? 0) > 0, label: "CV có ngoại ngữ", to: "/cvs" },
    { ok: (saved.data?.length ?? 0) > 0, label: "Lưu ít nhất một việc làm quan tâm", to: "/jobs" },
    { ok: (apps.data?.length ?? 0) > 0, label: "Gửi hồ sơ ứng tuyển đầu tiên", to: "/jobs" },
  ]
  const done = checklist.filter((c) => c.ok).length
  return (
    <>
      {/* lời chào + tóm tắt hồ sơ */}
      <section className="relative overflow-hidden rounded-2xl bg-hero p-6 md:p-8">
        <div className="absolute -right-16 -top-16 size-56 rounded-full bg-white/10" aria-hidden />
        <div className="absolute -bottom-20 right-24 size-40 rounded-full bg-white/5" aria-hidden />
        <div className="relative grid gap-4">
          <div className="grid gap-1">
            <h1 className="text-2xl font-bold tracking-tight md:text-3xl">Xin chào, {user?.full_name}</h1>
            <p className="text-primary-foreground/85">
              {p ? <>Hồ sơ <b>{p.title ?? cv?.filename}</b> · {EDU_LABEL[p.education_level ?? ""] ?? "chưa rõ học vấn"} · {months(p.total_experience_months)} kinh nghiệm
                {topCat && <> · hợp nhất với nhóm <b>{categoryName(topCat.category)}</b></>}</>
                : "Tải CV để nhận gợi ý việc làm và nhóm ngành phù hợp, kèm giải thích cho từng gợi ý."}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link to="/jobs" className={buttonVariants({ variant: "secondary" })}><Search />Tìm việc làm</Link>
            <Link to="/cvs" className={cn(buttonVariants({ variant: "outline" }), "border-white/40 bg-white/10 text-white hover:bg-white/20 hover:text-white")}><FileUp />{cv ? "Tải CV mới" : "Tải CV lên"}</Link>
            <Button variant="outline" className="border-white/40 bg-white/10 text-white hover:bg-white/20 hover:text-white" onClick={openChat}><Bot />Hỏi trợ lý AI</Button>
          </div>
        </div>
      </section>

      <div className="grid grid-cols-2 gap-3 md:gap-4 lg:grid-cols-4">
        <StatCard icon={FileText} label="CV đã phân tích" value={cvs.data?.filter((c) => c.parse_status === "done").length ?? 0} />
        <StatCard icon={Send} label="Đã ứng tuyển" value={apps.data?.length ?? 0} tone="violet" />
        <StatCard icon={CalendarDays} label="Mời phỏng vấn" value={count(["interview"])} tone="amber" />
        <StatCard icon={Target} label="Đã nhận / mời nhận việc" value={count(["offered", "hired"])} tone="green" />
      </div>

      <CandidateTodo apps={apps.data ?? []} cvs={cvs.data ?? []} invites={invites.data ?? []} />

      {!cvs.isLoading && !cv ? (
        <EmptyState icon={FileUp} title="Bắt đầu bằng việc tải CV của bạn"
          description="Hệ thống sẽ ẩn danh, trích xuất kỹ năng/kinh nghiệm và gợi ý việc làm phù hợp kèm giải thích."
          action={<Link to="/cvs" className={buttonVariants()}>Tải CV lên</Link>} />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="grid content-start gap-6 lg:col-span-2">
            <Card>
              <CardHeader className="flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <CardTitle className="flex items-center gap-2"><Sparkles className="size-5 text-primary" />Việc làm phù hợp với bạn</CardTitle>
                  <CardDescription className="truncate">Theo CV “{cv?.filename}” · xếp hạng bằng thuật toán so khớp</CardDescription>
                </div>
                <Link to="/cvs" className={buttonVariants({ variant: "outline", size: "sm" })}>Xem tất cả</Link>
              </CardHeader>
              <CardContent className="grid gap-3">
                {recs.isLoading && <Loading label="Đang tìm việc làm phù hợp…" />}
                {recs.data?.length === 0 && <p className="text-sm text-muted-foreground">Chưa có tin tuyển dụng phù hợp.</p>}
                {recs.data?.slice(0, 5).map((m) => <MatchItem key={m.job.id} m={m} onApply={setApplyJob} />)}
              </CardContent>
            </Card>
            <ApplicationsOverview apps={apps.data ?? []} />
          </div>

          <div className="grid content-start gap-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2"><ListChecks className="size-5 text-primary" />Hoàn thiện hồ sơ</CardTitle>
                <CardDescription>{done}/{checklist.length} bước để nhận gợi ý tốt hơn</CardDescription>
              </CardHeader>
              <CardContent className="grid gap-3">
                <Progress value={(done / checklist.length) * 100} />
                <ul className="grid gap-2 text-sm">
                  {checklist.map((c) => (
                    <li key={c.label}>
                      <Link to={c.to} className={cn("flex items-center gap-2 rounded-md hover:text-primary", c.ok && "text-muted-foreground")}>
                        {c.ok ? <CircleCheck className="size-4 shrink-0 text-emerald-600" /> : <Circle className="size-4 shrink-0 text-muted-foreground" />}
                        <span className={cn(c.ok && "line-through decoration-muted-foreground/40")}>{c.label}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>

            {gaps.length > 0 && (
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2"><TrendingUp className="size-5 text-amber-600" />Kỹ năng nên bổ sung</CardTitle>
                  <CardDescription>Được yêu cầu nhiều trong {recs.data?.length} việc phù hợp nhất mà CV chưa thể hiện</CardDescription>
                </CardHeader>
                <CardContent className="flex flex-wrap gap-2">
                  {gaps.map(([s, n]) => (
                    <Link key={s} to={`/jobs?q=${encodeURIComponent(s)}`} title={`${n}/${recs.data?.length} việc phù hợp yêu cầu`}
                      className="flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-sm text-amber-900 hover:border-amber-400">
                      {s}<span className="text-xs text-amber-700/70">{n}</span>
                    </Link>
                  ))}
                  <Link to="/skills" className="flex w-full items-center gap-1 pt-1 text-sm font-medium text-primary hover:underline">
                    Thử thêm kỹ năng để xem điểm tăng bao nhiêu<ArrowRight className="size-3.5" />
                  </Link>
                </CardContent>
              </Card>
            )}

            <Card>
              <CardHeader><CardTitle className="flex items-center gap-2"><Layers className="size-5 text-primary" />Nhóm ngành gợi ý</CardTitle>
                <CardDescription>So sánh CV với các tin tuyển dụng đã biết (kNN)</CardDescription></CardHeader>
              <CardContent className="grid gap-3">
                {cv?.category_suggestions?.map((c) => {
                  const Icon = categoryIcon(c.category)
                  return (
                    <Link key={c.category} to={`/jobs?category=${encodeURIComponent(c.category)}`} className="group flex items-center gap-3">
                      <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary group-hover:bg-primary group-hover:text-primary-foreground"><Icon className="size-4" /></span>
                      <div className="grid min-w-0 flex-1 gap-1">
                        <div className="flex min-w-0 justify-between gap-2 text-sm"><span className="min-w-0 truncate group-hover:text-primary">{categoryName(c.category)}</span><span className="shrink-0 tabular-nums">{pct(c.score)}</span></div>
                        <div className="h-1.5 rounded-full bg-muted"><div className="h-1.5 rounded-full bg-primary" style={{ width: pct(c.score) }} /></div>
                      </div>
                    </Link>
                  )
                })}
              </CardContent>
            </Card>

            <Card className="bg-hero">
              <CardContent className="grid gap-3">
                <Bot className="size-6" />
                <p className="font-medium">Hỏi trợ lý AI về CV của bạn</p>
                <p className="text-sm text-primary-foreground/80">Vì sao việc làm này được gợi ý? Bạn còn thiếu kỹ năng gì?</p>
                <Button variant="secondary" size="sm" className="w-fit" onClick={openChat}>Hỏi trợ lý ngay</Button>
              </CardContent>
            </Card>
          </div>
        </div>
      )}
      <ApplyDialog job={applyJob} onClose={() => setApplyJob(null)} />
    </>
  )
}

// Một việc làm được gợi ý: điểm thuật toán, thông tin tin, kỹ năng khớp / còn thiếu, lưu và ứng tuyển
function MatchItem({ m: { job, score, breakdown }, onApply }: { m: JobMatch; onApply: (j: Job) => void }) {
  return (
    <div className="grid gap-3 rounded-xl border p-4 transition-colors hover:border-primary/40 hover:bg-muted/30 sm:grid-cols-[auto_1fr_auto]">
      <ScoreRing value={score} size={56} stroke={5} />
      <div className="grid min-w-0 gap-1.5">
        <Link to={`/jobs/${job.id}`} className="line-clamp-1 font-semibold hover:text-primary">{job.title}</Link>
        <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1"><Wallet className="size-3.5" />{job.pay_text ?? salaryText(job.salary_min, job.salary_max)}</span>
          <span className="inline-flex items-center gap-1"><MapPin className="size-3.5" />{job.location ? titleCase(job.location) : "Không ghi"}</span>
          <span className="inline-flex items-center gap-1"><BriefcaseBusiness className="size-3.5" />{categoryName(job.category)}</span>
          {job.external_url && <span className="inline-flex items-center gap-1 text-violet-700"><Globe className="size-3.5" />{SOURCE_LABEL[job.source] ?? job.source}</span>}
        </div>
        <div className="flex flex-wrap gap-1">
          {breakdown.matched_skills.slice(0, 4).map((s) => (
            <span key={s} className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-xs text-emerald-800"><Check className="size-3" />{s}</span>
          ))}
          {breakdown.missing_skills.slice(0, 3).map((s) => (
            <span key={s} className="rounded-full border border-dashed px-2 py-0.5 text-xs text-muted-foreground" title="Kỹ năng tin yêu cầu mà CV chưa thể hiện">{s}</span>
          ))}
        </div>
        {/* "Còn thiếu: ..." đã hiện bằng các ô nét đứt ở trên */}
        <p className="line-clamp-2 text-xs text-muted-foreground">{breakdown.reasons.filter((r) => !r.startsWith("Còn thiếu")).join(" · ")}</p>
      </div>
      <div className="flex items-start gap-1 sm:flex-col sm:items-end">
        {job.external_url ? <ExternalApply job={job} /> : <Button size="sm" onClick={() => onApply(job)}>Ứng tuyển</Button>}
        <SaveJobButton job={job} />
      </div>
    </div>
  )
}

// Tiến trình ứng tuyển: số hồ sơ ở từng bước + vài hồ sơ gần nhất
function ApplicationsOverview({ apps }: { apps: Application[] }) {
  return (
    <Card>
      <CardHeader className="flex items-center justify-between gap-3">
        <div>
          <CardTitle className="flex items-center gap-2"><Send className="size-5 text-violet-600" />Tiến trình ứng tuyển</CardTitle>
          <CardDescription>Cập nhật theo thời gian thực khi nhà tuyển dụng xử lý hồ sơ</CardDescription>
        </div>
        <Link to="/applications" className={buttonVariants({ variant: "outline", size: "sm" })}>Chi tiết</Link>
      </CardHeader>
      <CardContent className="grid gap-4">
        <div className="grid grid-cols-5 gap-2">
          {PIPELINE.map((s) => (
            <div key={s} className={cn("grid gap-0.5 rounded-lg p-2.5 text-center", STATUS_STYLE[s])}>
              <span className="text-xl font-semibold tabular-nums">{apps.filter((a) => a.status === s).length}</span>
              <span className="text-[11px] leading-tight">{STATUS_LABEL[s]}</span>
            </div>
          ))}
        </div>
        {apps.length === 0 ? (
          <p className="text-sm text-muted-foreground">Bạn chưa ứng tuyển vị trí nào. Chọn một việc phù hợp ở trên và bấm “Ứng tuyển”.</p>
        ) : apps.slice(0, 3).map((a) => (
          <Link key={a.id} to="/applications" className="flex items-center gap-3 rounded-lg border p-3 text-sm hover:bg-muted/40">
            <CompanyLogo name={a.company_name} className="size-9 text-xs" />
            <div className="grid min-w-0 flex-1">
              <span className="truncate font-medium">{a.job_title ?? `Tin #${a.job_id}`}</span>
              <span className="text-xs text-muted-foreground">Nộp {timeAgo(a.created_at)}</span>
            </div>
            <StatusBadge status={a.status} />
          </Link>
        ))}
      </CardContent>
    </Card>
  )
}

// ---------------- Tìm việc làm (công khai, có bộ lọc; trạng thái lọc nằm trên URL để chia sẻ được) ----------------
const SALARY_OPTS = [["", "Tất cả"], ["5", "Từ 5 triệu"], ["10", "Từ 10 triệu"], ["15", "Từ 15 triệu"], ["20", "Từ 20 triệu"], ["30", "Từ 30 triệu"]] as const
const EXP_OPTS = [["", "Tất cả"], ["0", "Không yêu cầu"], ["12", "Tối đa 1 năm"], ["36", "Tối đa 3 năm"], ["60", "Tối đa 5 năm"]] as const

// nhóm lựa chọn dạng danh sách (bộ lọc bên trái)
function OptionList({ label, value, options, onChange }: { label: string; value: string; options: readonly (readonly [string, string])[]; onChange: (v: string) => void }) {
  return (
    <div className="grid gap-1" role="radiogroup" aria-label={label}>
      <span className="mb-1 text-sm font-medium">{label}</span>
      {options.map(([v, l]) => (
        <button key={v} type="button" role="radio" aria-checked={value === v} onClick={() => onChange(v)}
          className={cn("flex items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm transition-colors",
            value === v ? "bg-primary/10 font-medium text-primary" : "text-muted-foreground hover:bg-muted hover:text-foreground")}>
          <span className={cn("grid size-4 place-items-center rounded-full border", value === v && "border-primary")}>
            {value === v && <span className="size-2 rounded-full bg-primary" />}
          </span>{l}
        </button>
      ))}
    </div>
  )
}

// phân trang có số trang: 1 … 4 5 [6] 7 8 … 1772
function Pager({ page, pages, onPage }: { page: number; pages: number; onPage: (p: number) => void }) {
  const nums = [...new Set([1, page - 2, page - 1, page, page + 1, page + 2, pages])].filter((n) => n >= 1 && n <= pages).sort((x, y) => x - y)
  return (
    <nav className="flex flex-wrap items-center justify-center gap-1 pt-2" aria-label="Phân trang">
      <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => onPage(page - 1)}>Trước</Button>
      {nums.map((n, i) => (
        <span key={n} className="flex items-center gap-1">
          {i > 0 && n - nums[i - 1] > 1 && <span className="px-1 text-muted-foreground">…</span>}
          <Button variant={n === page ? "default" : "ghost"} size="sm" className="min-w-8 tabular-nums" aria-current={n === page ? "page" : undefined}
            onClick={() => onPage(n)}>{n.toLocaleString("vi-VN")}</Button>
        </span>
      ))}
      <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => onPage(page + 1)}>Sau</Button>
    </nav>
  )
}

const ORIGIN_OPTS = [["", "Tất cả nguồn"], ["internal", "Trong hệ thống"], ["external", "Trang việc làm khác"]] as const
// Lĩnh vực: bấm một nhóm ngành -> mở các lĩnh vực con của ngành đó (kèm số tin), bấm lĩnh vực con để lọc tiếp
function CategoryTree({ data, category, sub, onCategory, onSub }: {
  data: { category: string; count: number; subs: { slug: string; name: string; count: number }[] }[]
  category: string; sub: string; onCategory: (c: string) => void; onSub: (s: string) => void
}) {
  const row = "flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm transition-colors"
  return (
    <div className="grid grid-cols-1 gap-0.5" aria-label="Lĩnh vực">
      <span className="mb-1 text-sm font-medium">Lĩnh vực</span>
      <button type="button" onClick={() => onCategory("")}
        className={cn(row, !category ? "bg-primary/10 font-medium text-primary" : "text-muted-foreground hover:bg-muted hover:text-foreground")}>
        <Layers className="size-3.5" /><span className="flex-1">Tất cả lĩnh vực</span>
      </button>
      {data.map((c) => {
        const Icon = categoryIcon(c.category), open = c.category === category
        return (
          <div key={c.category} className="grid grid-cols-1">
            <button type="button" aria-expanded={open} onClick={() => onCategory(open && !sub ? "" : c.category)}
              className={cn(row, open ? "font-medium text-primary" : "text-muted-foreground hover:bg-muted hover:text-foreground", open && !sub && "bg-primary/10")}>
              <Icon className="size-3.5 shrink-0" /><span className="min-w-0 flex-1 truncate" title={categoryName(c.category)}>{categoryName(c.category)}</span>
              <span className="text-xs tabular-nums">{c.count.toLocaleString("vi-VN")}</span>
              <ChevronRight className={cn("size-3.5 shrink-0 transition-transform", open && "rotate-90")} />
            </button>
            {open && (
              <div className="ml-4 grid grid-cols-1 border-l pl-2">
                {c.subs.map((s) => (
                  <button key={s.slug} type="button" aria-pressed={sub === s.slug} onClick={() => onSub(sub === s.slug ? "" : s.slug)}
                    className={cn(row, "py-1", sub === s.slug ? "bg-primary/10 font-medium text-primary" : "text-muted-foreground hover:bg-muted hover:text-foreground")}>
                    <span className="min-w-0 flex-1 truncate" title={s.name}>{s.name}</span>
                    <span className="text-xs tabular-nums">{s.count.toLocaleString("vi-VN")}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}

export function JobsPage() {
  const { user } = useAuth()
  const [params, setParams] = useSearchParams()
  const [applyJob, setApplyJob] = useState<Job | null>(null)
  const [q, setQ] = useState(params.get("q") ?? "")
  const [loc, setLoc] = useState(params.get("location") ?? "")
  const [showFilters, setShowFilters] = useState(false) // điện thoại: bộ lọc thu gọn
  const f: JobQuery = {
    q: params.get("q") ?? "", category: params.get("category") ?? "", location: params.get("location") ?? "",
    salary_min: params.get("salary_min") ? Number(params.get("salary_min")) : undefined,
    exp_max: params.get("exp_max") ? Number(params.get("exp_max")) : undefined,
    subcategory: params.get("subcategory") ?? "", work_type: params.get("work_type") ?? "",
    origin: (params.get("origin") as JobQuery["origin"]) || undefined,
    sort: (params.get("sort") as JobQuery["sort"]) || "new", page: Number(params.get("page") ?? 1),
  }
  const set = (k: string, v: string | number | undefined) => {
    const p = new URLSearchParams(params)
    if (v === undefined || v === "" || v === "all") p.delete(k)
    else p.set(k, String(v))
    if (k !== "page") p.delete("page")
    if (k === "category") p.delete("subcategory")  // đổi nhóm ngành -> bỏ lĩnh vực con của nhóm cũ
    setParams(p)
  }
  // gõ tìm kiếm: chờ người dùng dừng gõ 300 ms rồi mới gọi API
  useEffect(() => {
    const t = setTimeout(() => { if (q !== (params.get("q") ?? "")) set("q", q) }, 300)
    return () => clearTimeout(t)
  }, [q])
  const overview = useQuery({ queryKey: ["overview"], queryFn: api.overview })
  const facets = useQuery({ queryKey: ["facets", f.work_type, f.origin], queryFn: () => api.facets({ work_type: f.work_type, origin: f.origin }) })
  const jobs = useQuery({ queryKey: ["jobs", f], queryFn: () => api.jobs(f) })
  const pages = Math.max(1, Math.ceil((jobs.data?.total ?? 0) / 20))
  const reset = () => { setQ(""); setLoc(""); setParams(new URLSearchParams()) }
  const active = [
    f.q && { k: "q", l: `“${f.q}”` },
    f.work_type && { k: "work_type", l: WORK_TYPE_LABEL[f.work_type] ?? f.work_type },
    f.origin && { k: "origin", l: f.origin === "external" ? "Trang việc làm khác" : "Trong hệ thống" },
    f.category && { k: "category", l: categoryName(f.category) },
    f.subcategory && { k: "subcategory", l: facets.data?.categories.find((c) => c.category === f.category)?.subs.find((s) => s.slug === f.subcategory)?.name ?? f.subcategory },
    f.location && { k: "location", l: titleCase(f.location) },
    f.salary_min != null && { k: "salary_min", l: `Từ ${f.salary_min} triệu` },
    f.exp_max != null && { k: "exp_max", l: EXP_OPTS.find(([v]) => v === String(f.exp_max))?.[1] ?? "" },
  ].filter(Boolean) as { k: string; l: string }[]
  const clearOne = (k: string) => { if (k === "q") setQ(""); if (k === "location") setLoc(""); set(k, "") }
  return (
    <div className={cn("grid gap-6", !user && "mx-auto max-w-6xl px-4 py-8")}>
      <section className="relative overflow-hidden rounded-2xl bg-hero p-5 md:p-8">
        <div className="absolute -top-24 -right-16 size-72 rounded-full bg-white/10" aria-hidden />
        <div className="relative grid gap-4">
          <div className="grid gap-1">
            <h1 className="text-2xl font-bold tracking-tight md:text-3xl">Việc làm</h1>
            <p className="text-white/85">
              <b>{((overview.data?.jobs_open ?? 0) + (overview.data?.external_open ?? 0)).toLocaleString("vi-VN")}</b> việc làm đang tuyển
              {!!overview.data?.external_open && <> (gồm <b>{overview.data.external_open.toLocaleString("vi-VN")}</b> việc freelance, làm từ xa từ trang việc làm khác)</>} ·{" "}
              {overview.data?.categories ?? 16} nhóm ngành · {user?.role === "candidate" ? "ứng tuyển và lưu tin ngay trên danh sách" : "đăng nhập để ứng tuyển"}
            </p>
          </div>
          <form className="flex flex-col gap-2 rounded-xl bg-white p-2 text-foreground shadow-lg sm:flex-row sm:items-center"
            onSubmit={(e) => { e.preventDefault(); const p = new URLSearchParams(params); q ? p.set("q", q) : p.delete("q"); loc.trim() ? p.set("location", loc.trim()) : p.delete("location"); p.delete("page"); setParams(p) }}>
            <div className="relative flex-1">
              <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input className="h-10 border-0 pl-9 shadow-none focus-visible:ring-0" placeholder="Tìm theo chức danh, yêu cầu…" value={q} onChange={(e) => setQ(e.target.value)} />
            </div>
            <span className="hidden h-6 w-px bg-border sm:block" />
            <div className="relative sm:w-56">
              <MapPin className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input aria-label="Địa điểm" className="h-10 border-0 pl-9 shadow-none focus-visible:ring-0" placeholder="Địa điểm, vd: Hà Nội" value={loc}
                onChange={(e) => setLoc(e.target.value)} onBlur={() => loc.trim() !== f.location && set("location", loc.trim())} />
            </div>
            <Button type="submit" size="lg" className="h-10 px-6">Tìm việc</Button>
          </form>
          <div className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1">
            {[{ slug: "", name: "Tất cả hình thức", count: facets.data?.all_work_types ?? 0 }, ...(facets.data?.work_types ?? [])].map((t) => {
              const on = (f.work_type ?? "") === t.slug
              return (
                <button key={t.slug || "all"} type="button" role="tab" aria-selected={on} onClick={() => set("work_type", t.slug)}
                  className={cn("flex shrink-0 items-center gap-1.5 rounded-full border px-3 py-1 text-sm transition-colors",
                    on ? "border-white bg-white text-primary" : "border-white/25 bg-white/10 text-white hover:bg-white/20")}>
                  {t.slug ? <BriefcaseBusiness className="size-3.5" /> : <Layers className="size-3.5" />}{t.name}
                  <span className={cn("text-xs tabular-nums", on ? "text-primary/70" : "text-white/70")}>{t.count.toLocaleString("vi-VN")}</span>
                </button>
              )
            })}
          </div>
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-[240px_1fr]">
        <Card className="h-fit min-w-0 lg:sticky lg:top-20">
          <CardContent className="grid grid-cols-1 gap-5">
            <div className="flex items-center justify-between">
              <button type="button" className="flex items-center gap-2 font-semibold lg:pointer-events-none" aria-expanded={showFilters}
                onClick={() => setShowFilters((v) => !v)}>
                <SlidersHorizontal className="size-4" />Bộ lọc
                <span className="text-xs font-normal text-muted-foreground lg:hidden">{showFilters ? "(thu gọn)" : "(mở)"}</span>
              </button>
              {active.length > 0 && <button type="button" className="text-xs text-primary hover:underline" onClick={reset}>Xóa tất cả</button>}
            </div>
            <div className={cn("grid-cols-1 gap-5 lg:grid", showFilters ? "grid" : "hidden")}>
            <CategoryTree data={facets.data?.categories ?? []} category={f.category ?? ""} sub={f.subcategory ?? ""}
              onCategory={(c) => set("category", c)} onSub={(s) => set("subcategory", s)} />
            <OptionList label="Nguồn tin" value={f.origin ?? ""} options={ORIGIN_OPTS} onChange={(v) => set("origin", v)} />
            <OptionList label="Mức lương" value={f.salary_min != null ? String(f.salary_min) : ""} options={SALARY_OPTS} onChange={(v) => set("salary_min", v)} />
            <OptionList label="Kinh nghiệm yêu cầu" value={f.exp_max != null ? String(f.exp_max) : ""} options={EXP_OPTS} onChange={(v) => set("exp_max", v)} />
            </div>
          </CardContent>
        </Card>
        <div className="grid content-start gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm">
              <b className="tabular-nums">{(jobs.data?.total ?? 0).toLocaleString("vi-VN")}</b> <span className="text-muted-foreground">việc làm phù hợp</span>
            </span>
            {active.map((a) => (
              <span key={a.k} className="flex items-center gap-1 rounded-full bg-primary/10 py-0.5 pr-1 pl-2.5 text-xs text-primary">
                {a.l}
                <button type="button" aria-label={`Bỏ lọc ${a.l}`} className="rounded-full p-0.5 hover:bg-primary/15" onClick={() => clearOne(a.k)}><X className="size-3" /></button>
              </span>
            ))}
            <Select items={{ new: "Mới nhất", salary: "Lương cao nhất" }} value={f.sort ?? "new"} onValueChange={(v) => set("sort", v === "new" ? "" : (v ?? ""))}>
              <SelectTrigger className="ml-auto w-40 bg-background" aria-label="Sắp xếp"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="new">Mới nhất</SelectItem>
                <SelectItem value="salary">Lương cao nhất</SelectItem>
              </SelectContent>
            </Select>
          </div>
          {user?.role === "candidate" && f.page === 1 && !active.length && (
            <Link to="/candidate" className="flex items-center gap-3 rounded-xl border border-primary/20 bg-primary/5 p-3 text-sm hover:bg-primary/10">
              <Sparkles className="size-5 shrink-0 text-primary" />
              <span className="flex-1">Muốn xem việc <b>xếp theo mức phù hợp với CV</b> của bạn? Xem gợi ý ở trang tổng quan.</span>
            </Link>
          )}
          {jobs.isLoading && <Loading />}
          {jobs.data?.items.length === 0 && <EmptyState icon={Search} title="Không tìm thấy việc làm phù hợp bộ lọc" description="Thử bỏ bớt điều kiện lọc."
            action={<Button variant="outline" onClick={reset}>Xóa bộ lọc</Button>} />}
          {jobs.data?.items.map((j) => (
            <JobCard key={j.id} job={j}
              action={user?.role === "candidate" && (
                <div className="flex shrink-0 items-center gap-1">
                  <SaveJobButton job={j} />
                  {j.external_url ? <ExternalApply job={j} /> : <Button size="sm" onClick={() => setApplyJob(j)}>Ứng tuyển</Button>}
                </div>)} />
          ))}
          {pages > 1 && <Pager page={f.page ?? 1} pages={pages} onPage={(n) => { set("page", n); window.scrollTo({ top: 0, behavior: "smooth" }) }} />}
        </div>
      </div>
      <ApplyDialog job={applyJob} onClose={() => setApplyJob(null)} />
    </div>
  )
}

// ---------------- Việc đã lưu ----------------
// Danh sách lưu dùng chung một query ["saved"] cho nút lưu ở mọi nơi.
function useSavedJobs() {
  const { user } = useAuth()
  return useQuery({ queryKey: ["saved"], queryFn: api.savedJobs, enabled: user?.role === "candidate" })
}

export function SaveJobButton({ job, withLabel }: { job: Job; withLabel?: boolean }) {
  const qc = useQueryClient()
  const saved = useSavedJobs()
  const isSaved = !!saved.data?.some((s) => s.id === job.id)
  const toggle = useMutation({
    mutationFn: () => (isSaved ? api.unsaveJob(job.id) : api.saveJob(job.id)),
    onSuccess: () => {
      toast.success(isSaved ? "Đã bỏ lưu tin" : "Đã lưu tin — xem lại ở mục Việc đã lưu")
      qc.invalidateQueries({ queryKey: ["saved"] })
    },
    onError: (e) => toast.error(e.message),
  })
  const label = isSaved ? "Bỏ lưu tin" : "Lưu tin"
  return (
    <Button variant={withLabel ? "outline" : "ghost"} size={withLabel ? "lg" : "icon-sm"} aria-label={label} aria-pressed={isSaved}
      title={label} disabled={toggle.isPending || saved.isLoading} onClick={() => toggle.mutate()}>
      <Bookmark className={cn(isSaved && "fill-primary text-primary")} />
      {withLabel && (isSaved ? "Đã lưu" : "Lưu tin")}
    </Button>
  )
}

export function SavedJobsPage() {
  const saved = useSavedJobs()
  const [applyJob, setApplyJob] = useState<Job | null>(null)
  return (
    <>
      <PageHeader icon={Bookmark} title="Việc đã lưu" description="Các tin bạn đánh dấu để xem lại. Lưu tin không gửi hồ sơ cho nhà tuyển dụng." />
      {saved.isLoading && <Loading />}
      {saved.data?.length === 0 && (
        <EmptyState icon={Bookmark} title="Bạn chưa lưu tin nào" description="Bấm biểu tượng dấu trang trên tin tuyển dụng để lưu lại."
          action={<Link to="/jobs" className={buttonVariants()}>Tìm việc làm</Link>} />
      )}
      <div className="grid gap-3">
        {saved.data?.map((j) => (
          <JobCard key={j.id} job={j}
            action={
              <div className="flex shrink-0 items-center gap-1">
                <SaveJobButton job={j} />
                {!j.is_open ? <Badge variant="destructive">Đã đóng</Badge>
                  : j.external_url ? <ExternalApply job={j} /> : <Button size="sm" onClick={() => setApplyJob(j)}>Ứng tuyển</Button>}
              </div>} />
        ))}
      </div>
      <ApplyDialog job={applyJob} onClose={() => setApplyJob(null)} />
    </>
  )
}

// ---------------- Chi tiết tin tuyển dụng ----------------
export function JobDetailPage() {
  const id = Number(useParams().id)
  const { user } = useAuth()
  const nav = useNavigate()
  const [applying, setApplying] = useState(false)
  const job = useQuery({ queryKey: ["job", id], queryFn: () => api.job(id) })
  useTitle(job.data?.title)
  const similar = useQuery({ queryKey: ["similar", id], queryFn: () => api.similarJobs(id) })
  const cvs = useQuery({ queryKey: ["cvs"], queryFn: api.myCVs, enabled: user?.role === "candidate" })
  const apps = useQuery({ queryKey: ["applications"], queryFn: api.myApplications, enabled: user?.role === "candidate" })
  const cv = latestDoneCV(cvs.data)
  const fit = useQuery({ queryKey: ["fit", id, cv?.id], queryFn: () => api.matchJob(id, cv!.id), enabled: !!cv })
  const applied = apps.data?.find((a) => a.job_id === id)
  const invites = useInvitations(user?.role === "candidate")
  const invited = invites.data?.find((i) => i.job_id === id && i.status === "sent")
  if (job.isLoading) return <Loading />
  if (!job.data) return <EmptyState title="Không tìm thấy tin tuyển dụng" />
  const j = job.data
  const CatIcon = categoryIcon(j.category)
  const facts: [LucideIcon, string, string][] = [
    [Wallet, j.pay_text ? "Thù lao" : "Mức lương", j.pay_text ?? salaryText(j.salary_min, j.salary_max)],
    [MapPin, "Địa điểm", j.location ? titleCase(j.location) : "Không ghi"],
    [GraduationCap, "Học vấn tối thiểu", EDU_LABEL[j.edu_min] ?? "—"],
    [Clock, "Kinh nghiệm", j.exp_months ? months(j.exp_months) : "Không yêu cầu"],
  ]
  return (
    <div className={cn("grid gap-6", !user && "mx-auto max-w-6xl px-4 py-8")}>
      <button type="button" onClick={() => nav(-1)} className="flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" />Quay lại
      </button>
      <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
        <div className="grid content-start gap-6">
          <Card className="gap-0 overflow-hidden pt-0">
            <div className="h-20 bg-hero" />
            <CardContent className="-mt-8 grid gap-5">
              <div className="flex flex-wrap items-end gap-4">
                {j.company_name
                  ? <CompanyLogo name={j.company_name} className="size-16 border-4 border-background bg-background text-lg shadow-sm" />
                  : <span className="grid size-16 shrink-0 place-items-center rounded-xl border-4 border-background bg-blue-50 text-primary shadow-sm"><CatIcon className="size-7" /></span>}
                <div className="grid min-w-0 flex-1 gap-0.5 pt-8">
                  <h1 className="text-2xl font-semibold tracking-tight">{j.title}</h1>
                  <p className="text-muted-foreground">{employerName(j)}</p>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
                {facts.map(([Icon, l, v]) => (
                  <div key={l} className="grid gap-0.5 rounded-xl bg-muted/50 p-3">
                    <span className="flex items-center gap-1.5 text-xs text-muted-foreground"><Icon className="size-3.5" />{l}</span>
                    <span className={cn("text-sm font-semibold", l === facts[0][1] && "text-emerald-700")}>{v}</span>
                  </div>
                ))}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <JobTags job={j} />
                {j.is_open ? <Badge className="bg-emerald-50 text-emerald-700">Đang tuyển</Badge> : <Badge variant="destructive">Đã đóng</Badge>}
                <span className="text-xs text-muted-foreground">Đăng {timeAgo(j.created_at)}</span>
                {j.deadline && <span className="flex items-center gap-1 text-xs text-muted-foreground"><CalendarClock className="size-3.5" />
                  Hạn nộp {new Date(j.deadline).toLocaleDateString("vi-VN")}</span>}
              </div>
              {invited && !applied && <InvitationNote inv={invited} />}
              {j.external_url && (
                <div className="grid gap-3 rounded-xl border border-violet-200 bg-violet-50/60 p-4 text-sm">
                  <p className="flex items-start gap-2 text-violet-900"><Globe className="mt-0.5 size-4 shrink-0" />
                    <span>Tin này lấy từ <a href={SOURCE_HOME[j.source]} target="_blank" rel="noopener noreferrer" className="font-medium underline">{SOURCE_LABEL[j.source] ?? j.source}</a> qua
                      API công khai và được hệ thống cập nhật mỗi ngày. Mức phù hợp với CV vẫn do thuật toán của hệ thống tính; bạn ứng tuyển và trao đổi trực tiếp trên trang gốc.</span></p>
                  <div className="flex flex-wrap items-center gap-2">
                    {j.is_open && <ExternalApply job={j} size="lg" />}
                    {user?.role === "candidate" && <SaveJobButton job={j} withLabel />}
                  </div>
                </div>
              )}
              {user?.role === "candidate" && !j.external_url && (
                <div className="flex flex-wrap items-center gap-2">
                  {applied
                    ? <div className="flex items-center gap-2 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800"><CircleCheck className="size-4" />Bạn đã ứng tuyển · <StatusBadge status={applied.status} /></div>
                    : <Button size="lg" disabled={!j.is_open} onClick={() => setApplying(true)}><Send />Ứng tuyển ngay</Button>}
                  <SaveJobButton job={j} withLabel />
                </div>)}
              {!user && !j.external_url && <Link to="/login" className={cn(buttonVariants({ size: "lg" }), "w-fit")}>Đăng nhập để ứng tuyển</Link>}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="flex items-center gap-2"><ListChecks className="size-5 text-primary" />Kỹ năng yêu cầu</CardTitle></CardHeader>
            <CardContent className="flex flex-wrap gap-1.5">
              {j.skills.length ? j.skills.map((s) => {
                const ok = fit.data?.breakdown.matched_skills.includes(s), miss = fit.data?.breakdown.missing_skills.includes(s)
                return (
                  <Badge key={s} variant={miss ? "outline" : "secondary"} className={cn(ok && "bg-emerald-50 text-emerald-700", miss && "text-muted-foreground")}>
                    {ok && <CircleCheck />}{miss && <CircleX />}{s}
                  </Badge>
                )
              }) : <span className="text-sm text-muted-foreground">Không ghi</span>}
            </CardContent>
          </Card>
          {j.description && <TextSection icon={FileText} title="Mô tả công việc" text={j.description} />}
          {j.requirements && <TextSection icon={Target} title="Yêu cầu ứng viên" text={j.requirements} />}
        </div>
        <div className="grid content-start gap-6 lg:sticky lg:top-20 lg:self-start">
          {user?.role === "candidate" && (
            <Card className="border-primary/20">
              <CardHeader><CardTitle className="flex items-center gap-2"><Sparkles className="size-4 text-primary" />Mức phù hợp với CV của bạn</CardTitle></CardHeader>
              <CardContent>
                {!cv ? <p className="text-sm text-muted-foreground">Tải CV để xem mức phù hợp. <Link to="/cvs" className="text-primary hover:underline">Tải CV</Link></p>
                  : fit.data ? <FitPanel b={fit.data.breakdown} /> : <Loading />}
              </CardContent>
            </Card>
          )}
          {!user && (
            <Card className="border-primary/20 bg-primary/5">
              <CardContent className="grid gap-3 text-sm">
                <span className="grid size-10 place-items-center rounded-lg bg-primary text-primary-foreground"><Sparkles className="size-5" /></span>
                <p className="font-medium">Bạn có hợp với việc này không?</p>
                <p className="text-muted-foreground">Tải CV lên để hệ thống tính mức phù hợp, chỉ ra kỹ năng đã khớp và còn thiếu — CV được ẩn danh trước khi xử lý.</p>
                <Link to="/register" className={cn(buttonVariants(), "w-fit")}>Đăng ký miễn phí</Link>
              </CardContent>
            </Card>
          )}
          <Card>
            <CardHeader><CardTitle>Việc làm tương tự</CardTitle></CardHeader>
            <CardContent className="grid gap-1">
              {similar.data?.length === 0 && <p className="text-sm text-muted-foreground">Chưa có.</p>}
              {similar.data?.map((s) => {
                const Icon = categoryIcon(s.category)
                return (
                  <Link key={s.id} to={`/jobs/${s.id}`} className="flex items-start gap-3 rounded-lg p-2 hover:bg-muted">
                    <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary"><Icon className="size-4" /></span>
                    <span className="grid min-w-0">
                      <span className="line-clamp-1 text-sm font-medium">{s.title}</span>
                      <span className="line-clamp-1 text-xs text-muted-foreground">
                        <span className="text-emerald-700">{s.pay_text ?? salaryText(s.salary_min, s.salary_max)}</span> · {s.location ? titleCase(s.location) : categoryName(s.category)}
                      </span>
                    </span>
                  </Link>
                )
              })}
            </CardContent>
          </Card>
        </div>
      </div>
      <ApplyDialog job={applying ? j : null} onClose={() => setApplying(false)} />
    </div>
  )
}

function TextSection({ icon: Icon, title, text }: { icon: LucideIcon; title: string; text: string }) {
  return (
    <Card>
      <CardHeader><CardTitle className="flex items-center gap-2"><Icon className="size-5 text-primary" />{title}</CardTitle></CardHeader>
      <CardContent className="text-sm leading-relaxed whitespace-pre-line text-muted-foreground">{text}</CardContent>
    </Card>
  )
}

/** Điểm phù hợp + kỹ năng khớp/thiếu + lý do (dùng ở chi tiết tin). */
export function FitPanel({ b }: { b: ScoreBreakdown }) {
  return (
    <div className="grid gap-3">
      <div className="flex items-center gap-3">
        <ScoreRing value={b.total} size={72} stroke={7} />
        <div className="grid text-sm"><span className="font-medium">Mức phù hợp</span><span className="text-muted-foreground">do thuật toán so khớp tính</span></div>
      </div>
      <ul className="grid gap-1 text-sm text-muted-foreground">{b.reasons.map((r) => <li key={r}>• {r}</li>)}</ul>
      {b.matched_skills.length > 0 && (
        <div className="grid gap-1"><span className="text-xs font-medium text-muted-foreground">Kỹ năng khớp</span>
          <div className="flex flex-wrap gap-1">{b.matched_skills.map((s) => <Badge key={s} className="bg-emerald-50 text-emerald-700">{s}</Badge>)}</div></div>
      )}
      {b.missing_skills.length > 0 && (
        <div className="grid gap-1"><span className="text-xs font-medium text-muted-foreground">Còn thiếu</span>
          <div className="flex flex-wrap gap-1">{b.missing_skills.map((s) => <Badge key={s} variant="outline" className="text-muted-foreground">{s}</Badge>)}</div></div>
      )}
    </div>
  )
}

function ApplyDialog({ job, onClose }: { job: Job | null; onClose: () => void }) {
  const qc = useQueryClient()
  const cvs = useQuery({ queryKey: ["cvs"], queryFn: api.myCVs, enabled: !!job })
  const ready = cvs.data?.filter((c) => c.parse_status === "done") ?? []
  const [cvId, setCvId] = useState<string>("")
  const apply = useMutation({
    mutationFn: () => api.apply(job!.id, Number(cvId)),
    onSuccess: (a) => {
      toast.success(`Đã ứng tuyển · điểm phù hợp ${Math.round((a.score ?? 0) * 100)}%`)
      qc.invalidateQueries({ queryKey: ["applications"] }); qc.invalidateQueries({ queryKey: ["invitations"] })
      onClose()
    },
    onError: (e) => toast.error(e.message),
  })
  return (
    <Dialog open={!!job} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>Ứng tuyển: {job?.title}</DialogTitle></DialogHeader>
        {ready.length === 0 ? (
          <p className="text-sm text-muted-foreground">Bạn chưa có CV đã phân tích. Hãy tải CV ở mục “CV của tôi”.</p>
        ) : (
          <div className="grid gap-3">
            <p className="text-sm text-muted-foreground">Nhà tuyển dụng thấy CV đã ẩn danh và điểm phù hợp; họ tên, email chỉ hiện khi bạn được mời phỏng vấn.</p>
            <Select items={Object.fromEntries(ready.map((c) => [String(c.id), c.filename]))} value={cvId} onValueChange={(v) => setCvId(v ?? "")}>
              <SelectTrigger className="w-full"><SelectValue placeholder="Chọn CV" /></SelectTrigger>
              <SelectContent>{ready.map((c) => <SelectItem key={c.id} value={String(c.id)}>{c.filename}</SelectItem>)}</SelectContent>
            </Select>
            <Button disabled={!cvId || apply.isPending} onClick={() => apply.mutate()}>Gửi hồ sơ</Button>
          </div>
        )}
      </DialogContent>
    </Dialog>
  )
}

// ---------------- CV của tôi ----------------
export function CVsPage() {
  const qc = useQueryClient()
  const { socket } = useAuth()
  const fileRef = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [drag, setDrag] = useState(false)
  // Socket.IO báo khi phân tích xong; hỏi lại mỗi 3 giây khi còn CV đang xử lý (dự phòng mất kết nối socket)
  const cvs = useQuery({
    queryKey: ["cvs"], queryFn: api.myCVs,
    refetchInterval: (q) => (q.state.data?.some((c) => c.parse_status === "pending" || c.parse_status === "processing") ? 3000 : false),
  })
  const reset = () => { setFile(null); if (fileRef.current) fileRef.current.value = "" }
  const upload = useMutation({
    mutationFn: api.uploadCV,
    onSuccess: () => {
      toast("Đã tải lên, đang phân tích…")
      reset()
      qc.invalidateQueries({ queryKey: ["cvs"] })
    },
    onError: (e) => toast.error(e.message),
  })
  useEffect(() => {
    if (!socket) return
    const h = () => qc.invalidateQueries({ queryKey: ["cvs"] })
    socket.on("cv_parsed", h)
    return () => { socket.off("cv_parsed", h) }
  }, [socket, qc])
  const onDrop = (e: DragEvent) => {
    e.preventDefault()
    setDrag(false)
    const f = e.dataTransfer.files[0]
    if (f) setFile(f)
  }
  return (
    <>
      <PageHeader icon={FileText} title="CV của tôi" description="Thông tin cá nhân (họ tên, email, SĐT, địa chỉ…) được ẩn danh trước khi phân tích và trước khi gửi tới AI." />
      <Card>
        <CardContent className="grid gap-5">
          <div onDragOver={(e) => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)} onDrop={onDrop}
            className={cn("grid justify-items-center gap-4 rounded-xl border-2 border-dashed p-8 text-center transition-colors",
              drag ? "border-primary bg-accent/50" : "border-border bg-muted/20")}>
            <div className="grid size-14 place-items-center rounded-2xl bg-primary/10 text-primary"><FileUp className="size-7" /></div>
            <div>
              <p className="font-medium">Kéo thả CV vào đây hoặc chọn file từ máy</p>
              <p className="text-sm text-muted-foreground">PDF, Word (DOCX) hoặc ảnh scan (PNG/JPG), tối đa 10 MB · CV tiếng Việt hoặc tiếng Anh</p>
            </div>
            <input ref={fileRef} type="file" accept=".pdf,.docx,.png,.jpg,.jpeg" className="sr-only" id="cv-file"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            {file ? (
              <div className="flex flex-wrap items-center justify-center gap-2">
                <span className="flex items-center gap-2 rounded-lg border bg-background px-3 py-1.5 text-sm">
                  <FileTypeIcon name={file.name} />{file.name}<span className="text-muted-foreground">· {(file.size / 1024 / 1024).toFixed(1)} MB</span>
                  <button type="button" aria-label="Bỏ chọn file" onClick={reset} className="text-muted-foreground hover:text-destructive"><X className="size-4" /></button>
                </span>
                <Button disabled={upload.isPending} onClick={() => upload.mutate(file)}>
                  {upload.isPending ? "Đang tải…" : "Tải lên"}
                </Button>
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <label htmlFor="cv-file" className={cn(buttonVariants({ variant: "outline" }), "cursor-pointer")}><FolderOpen />Chọn file</label>
                <Button disabled>Tải lên</Button>
              </div>
            )}
          </div>
          <div className="grid gap-3 text-sm sm:grid-cols-3">
            {[
              { icon: ShieldCheck, t: "1. Ẩn danh", d: "Che họ tên, liên hệ, ngày sinh, giới tính… trước mọi bước xử lý" },
              { icon: ScanSearch, t: "2. Trích xuất", d: "Chức danh, kỹ năng, học vấn, kinh nghiệm — kèm câu trích dẫn" },
              { icon: Target, t: "3. Gợi ý", d: "So khớp với tin tuyển dụng, giải thích kỹ năng khớp và còn thiếu" },
            ].map(({ icon: I, t, d }) => (
              <div key={t} className="flex items-start gap-3 rounded-lg bg-muted/40 p-3">
                <I className="mt-0.5 size-4 shrink-0 text-primary" />
                <div><p className="font-medium">{t}</p><p className="text-xs text-muted-foreground">{d}</p></div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
      {cvs.data?.length === 0 && <EmptyState icon={FileText} title="Chưa có CV nào" description="Tải CV đầu tiên để nhận gợi ý việc làm." />}
      {cvs.data?.map((cv) => <CVCard key={cv.id} cv={cv} />)}
    </>
  )
}

function FileTypeIcon({ name, className }: { name: string; className?: string }) {
  const ext = name.split(".").pop()?.toLowerCase()
  const [Icon, color] = ext === "pdf" ? [FileText, "text-rose-600"] : ext === "docx" ? [FileText, "text-blue-600"] : [FileImage, "text-emerald-600"]
  return <Icon className={cn("size-4 shrink-0", color, className)} />
}

function SkillGroup({ title, items, tone, p, field }: { title: string; items: string[]; tone: string; p: ParsedCV; field: string }) {
  if (!items.length) return null
  return (
    <div className="grid gap-1.5">
      <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{title} · {items.length}</span>
      <div className="flex flex-wrap gap-1.5">
        {items.map((s) => <span key={s} title={quote(p, field, s)} className={cn("rounded-full px-2.5 py-0.5 text-xs", tone)}>{s}</span>)}
      </div>
    </div>
  )
}

function CVCard({ cv }: { cv: CV }) {
  const qc = useQueryClient()
  const del = useMutation({
    mutationFn: () => api.deleteCV(cv.id),
    onSuccess: () => { toast.success("Đã xóa CV"); qc.invalidateQueries({ queryKey: ["cvs"] }) },
    onError: (e) => toast.error(e.message),
  })
  const p = cv.parsed
  const busy = cv.parse_status === "pending" || cv.parse_status === "processing"
  const tone = cv.parse_status === "failed" ? "destructive" : cv.parse_status === "done" ? "default" : "secondary"
  return (
    <Card className="overflow-hidden">
      <CardHeader className="flex items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3">
          <div className="grid size-11 shrink-0 place-items-center rounded-xl border bg-muted/40"><FileTypeIcon name={cv.filename} className="size-5" /></div>
          <div className="min-w-0">
            <CardTitle className="truncate text-base">{cv.filename}</CardTitle>
            <CardDescription>Tải lên {timeAgo(cv.created_at)}{p?.title ? ` · ${p.title}` : ""}</CardDescription>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <Badge variant={tone}>{busy && <LoaderCircle className="animate-spin" />}{PARSE_LABEL[cv.parse_status]}</Badge>
          <ConfirmButton title="Xóa CV này?" confirmLabel="Xóa CV" busy={del.isPending} onConfirm={() => del.mutate()}
            description={<>File gốc “{cv.filename}”, nội dung đã trích xuất và hội thoại với trợ lý về CV này sẽ bị xóa vĩnh viễn.</>}
            trigger={<Button size="icon-sm" variant="ghost" aria-label="Xóa CV" title="Xóa CV" className="text-muted-foreground hover:text-destructive"><Trash2 /></Button>} />
        </div>
      </CardHeader>
      <CardContent className="grid gap-5 text-sm">
        {busy && <p className="flex items-center gap-2 text-muted-foreground"><LoaderCircle className="size-4 animate-spin" />Đang ẩn danh và trích xuất thông tin, thường mất vài giây…</p>}
        {cv.parse_error && <p className="text-destructive">{cv.parse_error}</p>}
        {p && (
          <div className="grid gap-4">
            <div className="grid gap-3 sm:grid-cols-3">
              <Info icon={BriefcaseBusiness} label="Chức danh" value={p.title ?? "—"} />
              <Info icon={GraduationCap} label="Học vấn" value={EDU_LABEL[p.education_level ?? ""] ?? "—"} />
              <Info icon={Clock} label="Kinh nghiệm" value={months(p.total_experience_months)} />
            </div>
            <div className="grid gap-3 rounded-xl border p-4">
              <SkillGroup title="Kỹ năng chuyên môn" items={p.technical_skills} tone="bg-primary/10 text-primary" p={p} field="technical_skills" />
              <SkillGroup title="Kỹ năng mềm" items={p.soft_skills} tone="bg-violet-50 text-violet-700" p={p} field="soft_skills" />
              <SkillGroup title="Ngoại ngữ" items={p.languages} tone="bg-emerald-50 text-emerald-700" p={p} field="languages" />
              {!p.technical_skills.length && !p.soft_skills.length && <p className="text-muted-foreground">Chưa nhận ra kỹ năng nào — hãy ghi rõ mục “Kỹ năng” trong CV.</p>}
            </div>
            <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <Lightbulb className="size-3.5" />
              Phân tích bằng {cv.parse_method === "llm" ? "AI (mỗi thông tin kèm câu trích dẫn từ CV — rê chuột lên kỹ năng để xem)" : "bộ quy tắc"}
              {p.dropped?.length ? ` · đã loại ${p.dropped.length} thông tin không tìm thấy trong CV` : ""}
            </p>
          </div>
        )}
        {cv.category_suggestions && (
          <div className="grid gap-2">
            <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">Nhóm ngành phù hợp</span>
            <div className="grid gap-2 sm:grid-cols-3">
              {cv.category_suggestions.map((c) => {
                const Icon = categoryIcon(c.category)
                return (
                  <Link key={c.category} to={`/jobs?category=${encodeURIComponent(c.category)}`} className="flex items-center gap-2 rounded-lg border p-2.5 hover:border-primary">
                    <Icon className="size-4 shrink-0 text-primary" />
                    <span className="min-w-0 flex-1 truncate text-xs">{categoryName(c.category)}</span>
                    <span className="text-xs font-medium tabular-nums">{pct(c.score)}</span>
                  </Link>
                )
              })}
            </div>
          </div>
        )}
        {cv.parse_status === "done" && <Recommendations cv={cv} />}
      </CardContent>
    </Card>
  )
}

function Info({ icon: Icon, label, value }: { icon: LucideIcon; label: string; value: string }) {
  return (
    <div className="flex items-center gap-3 rounded-lg bg-muted/50 p-3">
      <Icon className="size-4 shrink-0 text-muted-foreground" />
      <div className="min-w-0"><div className="text-xs text-muted-foreground">{label}</div><div className="truncate font-medium">{value}</div></div>
    </div>
  )
}

// Gợi ý việc làm cho một CV: truy hồi bằng vector (pgvector) rồi xếp hạng lại bằng điểm thuật toán. Lọc theo nhóm ngành hợp với
// CV -> lĩnh vực con của nhóm đó, hình thức làm việc, nguồn tin; máy chủ lọc ngay trong truy vấn nên nhóm nhỏ vẫn đủ kết quả.
function Recommendations({ cv }: { cv: CV }) {
  const [open, setOpen] = useState(false)
  const [applyJob, setApplyJob] = useState<Job | null>(null)
  const [f, setF] = useState<MatchFilter>({})
  const [ext, setExt] = useState<ExternalSearch | null>(null)
  const recs = useQuery({ queryKey: ["match", cv.id, 10, f], queryFn: () => api.matchJobs(cv.id, 10, f), enabled: open })
  const facets = useQuery({ queryKey: ["facets", f.work_type ?? "", f.origin ?? ""], enabled: open && !!f.category,
    queryFn: () => api.facets({ work_type: f.work_type, origin: f.origin }) })
  const subs = facets.data?.categories.find((c) => c.category === f.category)?.subs.filter((s) => s.count > 0) ?? []
  const set = (k: keyof MatchFilter, v: string) =>
    setF((o) => ({ ...o, [k]: v || undefined, ...(k === "category" ? { subcategory: undefined } : {}) }))
  if (!open) return <Button variant="outline" className="w-fit" onClick={() => setOpen(true)}><Sparkles />Gợi ý việc làm phù hợp</Button>
  return (
    <div className="grid gap-3 border-t pt-4" data-testid="recommendations">
      <div className="flex flex-wrap items-center gap-2">
        <b>Việc làm phù hợp nhất</b>
        <span className="ml-auto"><ExternalSearchButton cv={cv} onResult={setExt} /></span>
      </div>
      {ext && (
        <div className="grid gap-2 rounded-xl border border-primary/30 bg-primary/5 p-3" data-testid="external-results">
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <Globe className="size-4 text-primary" /><b>Tìm thêm trên trang khác</b>
            <span className="text-muted-foreground">{ext.found} tin cùng nhóm ngành với CV{ext.other_industry ? ` (bỏ ${ext.other_industry} tin ngành khác)` : ""} · từ khóa: {ext.queries.join(", ")}</span>
            <Button size="icon-sm" variant="ghost" className="ml-auto" aria-label="Đóng kết quả tìm thêm" onClick={() => setExt(null)}><X /></Button>
          </div>
          {ext.failed.length > 0 && <p className="text-xs text-amber-700">Chưa lấy được tin từ {ext.failed.join(", ")} — thử lại sau.</p>}
          {ext.jobs.length === 0 ? <p className="text-sm text-muted-foreground">Không tìm thấy tin đang mở cùng nhóm ngành với CV cho các từ khóa này.</p>
            : ext.jobs.map((m) => <MatchItem key={m.job.id} m={m} onApply={setApplyJob} />)}
        </div>
      )}
      <div className="grid gap-2 text-sm">
        <Chips value={f.category ?? ""} onChange={(v) => set("category", v)}
          items={[{ key: "", label: "Mọi nhóm ngành" },
            ...(cv.category_suggestions ?? []).map((c) => ({ key: c.category, label: `${categoryName(c.category)} · ${pct(c.score)}` }))]} />
        {f.category && subs.length > 0 && (
          <div className="grid gap-1.5 rounded-lg bg-muted/40 p-2.5">
            <span className="text-xs text-muted-foreground">Lĩnh vực con của {categoryName(f.category)} (số tin đang mở)</span>
            <Chips value={f.subcategory ?? ""} onChange={(v) => set("subcategory", v)}
              items={[{ key: "", label: "Tất cả" }, ...subs.map((s) => ({ key: s.slug, label: s.name, count: s.count }))]} />
          </div>
        )}
        <div className="flex flex-wrap gap-x-4 gap-y-2">
          <Chips value={f.work_type ?? ""} onChange={(v) => set("work_type", v)}
            items={[{ key: "", label: "Mọi hình thức" }, ...Object.entries(WORK_TYPE_LABEL).map(([k, l]) => ({ key: k, label: l }))]} />
          <Chips value={f.origin ?? ""} onChange={(v) => set("origin", v)}
            items={[{ key: "", label: "Mọi nguồn" }, { key: "internal", label: "Trong hệ thống" }, { key: "external", label: "Trang việc làm khác" }]} />
        </div>
      </div>
      {recs.isLoading && <Loading label="Đang tìm việc làm phù hợp…" />}
      {recs.error && <p className="text-destructive">{recs.error.message}</p>}
      {recs.data?.length === 0 && <p className="text-muted-foreground">Chưa có tin tuyển dụng phù hợp với bộ lọc này.</p>}
      {recs.data?.map((m) => <MatchItem key={m.job.id} m={m} onApply={setApplyJob} />)}
      <ApplyDialog job={applyJob} onClose={() => setApplyJob(null)} />
    </div>
  )
}

// Ứng viên tự tìm thêm việc cho CV trên trang việc làm khác: hộp thoại cho xem đúng từ khóa sẽ gửi đi trước khi tìm
function ExternalSearchButton({ cv, onResult }: { cv: CV; onResult: (r: ExternalSearch) => void }) {
  const qc = useQueryClient()
  const [open, setOpen] = useState(false)
  const pv = useQuery({ queryKey: ["external-preview", cv.id], queryFn: () => api.externalPreview(cv.id), enabled: open })
  const run = useMutation({
    mutationFn: () => api.externalSearch(cv.id),
    onSuccess: (r) => {
      onResult(r); setOpen(false)
      toast.success(`Tìm thấy ${r.found} tin cùng nhóm ngành trên trang khác${r.new ? ` · ${r.new} tin mới vào hệ thống` : ""}`)
      for (const key of ["external-preview", "match", "facets", "jobs"]) qc.invalidateQueries({ queryKey: [key] })
    },
    onError: (e) => { toast.error(e.message); qc.invalidateQueries({ queryKey: ["external-preview"] }) },
  })
  const d = pv.data
  return (
    <>
      <Button size="sm" variant="outline" onClick={() => setOpen(true)}><Globe />Tìm thêm trên trang khác</Button>
      <Dialog open={open} onOpenChange={(o) => !run.isPending && setOpen(o)}>
        <DialogContent>
          <DialogHeader><DialogTitle>Tìm thêm việc cho CV này trên trang khác</DialogTitle></DialogHeader>
          {pv.isLoading && <Loading />}
          {pv.error && <p className="text-sm text-destructive">{pv.error.message}</p>}
          {d && (d.queries.length === 0 ? (
            <p className="text-sm text-muted-foreground">CV chưa có kỹ năng nào để tìm — hãy bổ sung mục Kỹ năng trong CV.</p>
          ) : (
            <div className="grid gap-3 text-sm">
              <p>Hệ thống tìm trên <b>{d.sources.join(", ")}</b> (API công khai) theo các từ khóa dưới đây — nhóm ngành hợp nhất và kỹ năng chính của CV — rồi giữ tin cùng nhóm ngành với CV và chấm mức phù hợp bằng cùng thuật toán như mọi tin khác.</p>
              <div className="flex flex-wrap gap-1.5">{d.queries.map((q) => <Badge key={q} variant="secondary">{q}</Badge>)}</div>
              <p className="flex items-start gap-2 rounded-lg bg-muted/50 p-2.5 text-muted-foreground">
                <ShieldCheck className="mt-0.5 size-4 shrink-0 text-emerald-600" />
                Chỉ gửi các từ khóa trên — không gửi CV, họ tên hay thông tin liên hệ của bạn. Bạn ứng tuyển trên trang gốc của tin.
              </p>
              <div className="flex items-center gap-2">
                <span className="text-muted-foreground">Còn {d.remaining}/{d.daily} lượt hôm nay</span>
                <Button className="ml-auto" disabled={!d.remaining || run.isPending} onClick={() => run.mutate()}>
                  {run.isPending ? <><LoaderCircle className="animate-spin" />Đang tìm…</> : <><Search />Tìm ngay</>}
                </Button>
              </div>
            </div>
          ))}
        </DialogContent>
      </Dialog>
    </>
  )
}

function quote(p: ParsedCV, field: string, value: string) {
  return p.evidence?.[field]?.find((e) => e.value === value)?.evidence
}

// ---------------- Việc đã ứng tuyển ----------------
const APP_FILTERS = [
  { key: "all", label: "Tất cả", match: () => true },
  { key: "active", label: "Đang xử lý", match: (s: string) => s === "submitted" || s === "reviewing" },
  { key: "interview", label: "Phỏng vấn", match: (s: string) => s === "interview" },
  { key: "result", label: "Có kết quả", match: (s: string) => s === "offered" || s === "hired" || s === "rejected" },
] as const

export function ApplicationsPage() {
  const qc = useQueryClient()
  const apps = useQuery({ queryKey: ["applications"], queryFn: api.myApplications })
  const [filter, setFilter] = useState<(typeof APP_FILTERS)[number]["key"]>("all")
  const withdraw = useMutation({
    mutationFn: api.withdrawApplication,
    onSuccess: () => { toast.success("Đã rút hồ sơ"); qc.invalidateQueries({ queryKey: ["applications"] }) },
    onError: (e) => toast.error(e.message),
  })
  const answer = useMutation({
    mutationFn: ({ id, accept }: { id: number; accept: boolean }) => api.answerOffer(id, accept),
    onSuccess: (_, v) => {
      toast.success(v.accept ? "Đã nhận lời mời nhận việc · nhà tuyển dụng đã được báo" : "Đã từ chối lời mời · nhà tuyển dụng đã được báo")
      qc.invalidateQueries({ queryKey: ["applications"] })
    },
    onError: (e) => toast.error(e.message),
  })
  const [params] = useSearchParams()
  const focus = Number(params.get("focus")) || null  // từ "Việc cần làm" / thông báo
  useEffect(() => {
    if (focus && apps.data) document.getElementById(`app-${focus}`)?.scrollIntoView({ behavior: "smooth", block: "center" })
  }, [focus, apps.data])
  const f = APP_FILTERS.find((x) => x.key === filter)!
  const list = (apps.data ?? []).filter((a) => f.match(a.status))
  return (
    <>
      <PageHeader icon={Send} title="Việc đã ứng tuyển" description="Trạng thái hồ sơ được cập nhật theo thời gian thực khi nhà tuyển dụng xử lý." />
      <InvitationsCard />
      {apps.isLoading && <Loading />}
      {apps.data?.length === 0 ? (
        <EmptyState icon={BriefcaseBusiness} title="Bạn chưa ứng tuyển vị trí nào"
          action={<Link to="/jobs" className={buttonVariants()}>Tìm việc làm</Link>} />
      ) : apps.data && (
        <>
          <div className="flex flex-wrap gap-2" role="tablist">
            {APP_FILTERS.map((x) => (
              <button key={x.key} type="button" role="tab" aria-selected={filter === x.key} onClick={() => setFilter(x.key)}
                className={cn("flex items-center gap-2 rounded-full border px-3.5 py-1.5 text-sm transition-colors",
                  filter === x.key ? "border-primary bg-primary text-primary-foreground" : "bg-background hover:border-primary/50")}>
                {x.label}
                <span className={cn("rounded-full px-1.5 text-xs tabular-nums", filter === x.key ? "bg-white/20" : "bg-muted")}>
                  {apps.data.filter((a) => x.match(a.status)).length}
                </span>
              </button>
            ))}
          </div>
          {list.length === 0 && <p className="py-8 text-center text-sm text-muted-foreground">Không có hồ sơ nào ở mục này.</p>}
          <div className="grid gap-3">
            {list.map((a) => (
              <Card key={a.id} id={`app-${a.id}`} className={cn("scroll-mt-20", a.id === focus && "ring-2 ring-primary/50")}>
                <CardContent className="grid gap-4">
                  <div className="flex flex-wrap items-start gap-4">
                    <CompanyLogo name={a.company_name} />
                    <div className="grid min-w-0 flex-1 gap-0.5">
                      <Link to={`/jobs/${a.job_id}`} className="line-clamp-1 font-semibold hover:text-primary">{a.job_title ?? `Tin #${a.job_id}`}</Link>
                      <span className="text-sm text-muted-foreground">{a.company_name ?? "Nhà tuyển dụng trên VietJobs"} · nộp {new Date(a.created_at).toLocaleDateString("vi-VN")}</span>
                    </div>
                    <div className="flex items-center gap-3">
                      <div className="grid justify-items-center text-xs text-muted-foreground"><ScoreRing value={a.score} size={44} stroke={4} />phù hợp</div>
                      {a.status !== "hired" && (
                        <ConfirmButton title="Rút hồ sơ ứng tuyển?" confirmLabel="Rút hồ sơ" busy={withdraw.isPending}
                          description={<>Hồ sơ ứng tuyển “{a.job_title}” sẽ bị xóa khỏi danh sách của nhà tuyển dụng. Bạn có thể ứng tuyển lại sau.</>}
                          onConfirm={() => withdraw.mutate(a.id)}
                          trigger={<Button size="sm" variant="ghost" className="text-muted-foreground"><Undo2 />Rút hồ sơ</Button>} />
                      )}
                    </div>
                  </div>
                  <StatusStepper status={a.status} appId={a.id} />
                  <ApplicationExtras a={a} answer={(accept) => answer.mutate({ id: a.id, accept })} answering={answer.isPending} />
                </CardContent>
              </Card>
            ))}
          </div>
        </>
      )}
    </>
  )
}

// Chi tiết theo từng hồ sơ: lịch phỏng vấn (xác nhận / xin đổi), lời mời nhận việc, thư của NTD, lịch sử
function ApplicationExtras({ a, answer, answering }: { a: Application; answer: (accept: boolean) => void; answering: boolean }) {
  const qc = useQueryClient()
  const [open, setOpen] = useState(false)
  const [ask, setAsk] = useState<Interview | null>(null)
  const [note, setNote] = useState("")
  const tl = useQuery({ queryKey: ["timeline", a.id], queryFn: () => api.timeline(a.id), enabled: a.status !== "submitted" || open })
  const respond = useMutation({
    mutationFn: ({ iv, r }: { iv: Interview; r: "confirmed" | "reschedule" }) => api.respondInterview(iv.id, r, r === "reschedule" ? note : undefined),
    onSuccess: (_, v) => {
      toast.success(v.r === "confirmed" ? "Đã xác nhận tham gia · nhà tuyển dụng đã được báo" : "Đã gửi đề nghị đổi lịch · chờ nhà tuyển dụng hẹn lại")
      setAsk(null); setNote("")
      qc.invalidateQueries({ queryKey: ["timeline", a.id] })
    },
    onError: (e) => toast.error(e.message),
  })
  const now = Date.now()
  const iv = tl.data?.interviews.filter((x) => x.status === "scheduled" && new Date(x.at).getTime() > now).at(-1)
  const rejectMsg = a.status === "rejected" ? tl.data?.events.filter((e) => e.type === "rejected").at(-1)?.data.message as string | undefined : undefined
  const left = daysLeft(a.offer_deadline)
  const expired = a.status === "offered" && left != null && left < 0
  return (
    <>
      {iv && (
        <div className="grid gap-3 rounded-lg border border-violet-200 bg-violet-50/70 p-4 text-sm text-violet-950">
          <div className="flex flex-wrap items-center gap-2">
            <span className="flex items-center gap-1.5 font-semibold"><CalendarClock className="size-4" />Phỏng vấn vòng {iv.round}</span>
            <Badge variant="outline" className="border-violet-300 bg-white">{MODE_LABEL[iv.mode]}</Badge>
            <ResponseBadge r={iv.candidate_response} />
          </div>
          <div className="grid gap-x-6 gap-y-1.5 sm:grid-cols-2">
            <span className="flex items-center gap-1.5"><Clock className="size-3.5" />{fmtDateTime(iv.at)} · {iv.duration_min} phút</span>
            <Where iv={iv} />
            {iv.interviewer && <span className="flex items-center gap-1.5"><UserRound className="size-3.5" />Người phỏng vấn: {iv.interviewer}</span>}
          </div>
          {iv.message && <p className="whitespace-pre-line rounded-md bg-white/80 p-3 text-violet-900">{iv.message}</p>}
          {iv.candidate_response === "reschedule" && iv.response_note && <p className="text-xs">Bạn đã xin đổi lịch: “{iv.response_note}”</p>}
          <div className="flex flex-wrap gap-2">
            {iv.candidate_response !== "confirmed" && (
              <Button size="sm" disabled={respond.isPending} onClick={() => respond.mutate({ iv, r: "confirmed" })}><CircleCheck />Xác nhận tham gia</Button>)}
            {iv.candidate_response !== "reschedule" && <Button size="sm" variant="outline" className="bg-white" onClick={() => setAsk(iv)}><CalendarDays />Xin đổi lịch</Button>}
            <Button size="sm" variant="ghost" onClick={() => api.downloadIcs(iv.id).catch((e) => toast.error(e.message))}><Download />Thêm vào lịch (.ics)</Button>
          </div>
        </div>
      )}
      {a.status === "offered" && (
        <div className={cn("grid gap-3 rounded-lg border p-4 text-sm", expired ? "border-slate-200 bg-slate-50 text-slate-700" : "border-emerald-200 bg-emerald-50 text-emerald-950")}>
          <span className="flex items-center gap-1.5 font-semibold"><PartyPopper className="size-4" />
            {expired ? "Lời mời nhận việc đã hết hạn trả lời" : "Bạn nhận được lời mời nhận việc"}</span>
          <div className="grid gap-x-6 gap-y-1 sm:grid-cols-3">
            {a.offer_salary != null && <span className="flex items-center gap-1.5"><Wallet className="size-3.5" />Lương: <b>{a.offer_salary.toLocaleString("vi-VN")} triệu/tháng</b></span>}
            {a.offer_start && <span className="flex items-center gap-1.5"><CalendarDays className="size-3.5" />Bắt đầu: <b>{fmtDate(a.offer_start)}</b></span>}
            {a.offer_deadline && <span className="flex items-center gap-1.5"><Clock className="size-3.5" />Trả lời trước: <b>{fmtDate(a.offer_deadline)}</b>
              {!expired && left != null && <span className="text-xs">({left === 0 ? "hôm nay" : `còn ${left} ngày`})</span>}</span>}
          </div>
          {a.offer_message && <p className="whitespace-pre-line rounded-md bg-white/80 p-3">{a.offer_message}</p>}
          {expired ? <p className="text-xs">Liên hệ nhà tuyển dụng nếu bạn vẫn quan tâm — họ có thể gửi lại lời mời với hạn mới.</p> : (
            <div className="flex flex-wrap gap-2">
              <ConfirmButton title="Nhận lời mời nhận việc?" confirmLabel="Nhận lời" busy={answering}
                description={<>Hồ sơ “{a.job_title}” sẽ chuyển sang “Đã tuyển” và nhà tuyển dụng được báo ngay.</>}
                onConfirm={() => answer(true)}
                trigger={<Button size="sm" className="bg-emerald-600 hover:bg-emerald-700"><CircleCheck />Nhận lời</Button>} />
              <ConfirmButton title="Từ chối lời mời nhận việc?" confirmLabel="Từ chối lời mời" busy={answering}
                description={<>Hồ sơ “{a.job_title}” sẽ kết thúc; nhà tuyển dụng thấy bạn đã từ chối lời mời.</>}
                onConfirm={() => answer(false)}
                trigger={<Button size="sm" variant="outline" className="bg-white"><CircleX />Từ chối</Button>} />
            </div>
          )}
        </div>
      )}
      {a.offer_response === "declined" && <p className="text-sm text-muted-foreground">Bạn đã từ chối lời mời nhận việc này.</p>}
      {rejectMsg && <p className="whitespace-pre-line rounded-lg border bg-muted/40 p-3 text-sm text-muted-foreground">{rejectMsg}</p>}
      <div>
        <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open}
          className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground hover:text-primary">
          <History className="size-3.5" />{open ? "Ẩn lịch sử hồ sơ" : "Xem lịch sử hồ sơ"}<ChevronDown className={cn("size-3.5 transition-transform", open && "rotate-180")} />
        </button>
        {open && <div className="mt-3 pl-1.5">{tl.isLoading ? <Loading /> : <TimelineList events={tl.data?.events ?? []} view="candidate" />}</div>}
      </div>
      <Dialog open={!!ask} onOpenChange={(o) => !o && setAsk(null)}>
        <DialogContent>
          <DialogHeader><DialogTitle>Xin đổi lịch phỏng vấn</DialogTitle></DialogHeader>
          <form className="grid gap-3" onSubmit={(e) => { e.preventDefault(); if (ask) respond.mutate({ iv: ask, r: "reschedule" }) }}>
            <p className="text-sm text-muted-foreground">Cho nhà tuyển dụng biết lý do và khung giờ bạn có thể tham gia; họ sẽ hẹn lại trên hệ thống.</p>
            <Textarea required minLength={5} rows={4} value={note} onChange={(e) => setNote(e.target.value)}
              placeholder="VD: Em bận thi cuối kỳ sáng thứ Ba, có thể tham gia chiều thứ Tư hoặc cả ngày thứ Năm ạ." />
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setAsk(null)}>Hủy</Button>
              <Button type="submit" disabled={respond.isPending || note.trim().length < 5}>Gửi đề nghị</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </>
  )
}

// Các bước của một hồ sơ; bị từ chối thì dừng ở bước đã đạt và hiện nhãn đỏ
function StatusStepper({ status, appId }: { status: string; appId?: number }) {
  const rejected = status === "rejected"
  // bị từ chối: lấy bước đã đạt trước đó từ nhật ký hồ sơ (cùng khóa truy vấn với phần lịch sử nên không gọi thêm)
  const tl = useQuery({ queryKey: ["timeline", appId], queryFn: () => api.timeline(appId!), enabled: rejected && !!appId })
  const from = tl.data?.events.filter((e) => e.type === "rejected").at(-1)?.data.from as string | undefined
  const cur = PIPELINE.indexOf((rejected ? from : status) as (typeof PIPELINE)[number])
  return (
    <div className="grid gap-2">
      <ol className="flex items-center">
        {PIPELINE.map((s, i) => {
          const reached = i <= cur
          return (
            <li key={s} className="flex flex-1 items-center last:flex-none">
              <div className="grid justify-items-center gap-1">
                <span className={cn("grid size-7 place-items-center rounded-full border-2 text-xs font-semibold",
                  reached ? "border-primary bg-primary text-primary-foreground" : "border-muted-foreground/25 bg-background text-muted-foreground",
                  i === cur && (rejected ? "border-rose-500 bg-rose-500 ring-4 ring-rose-500/15" : "ring-4 ring-primary/15"))}>
                  {rejected && i === cur ? <X className="size-3.5" /> : reached && i < cur ? <Check className="size-3.5" /> : i + 1}
                </span>
                <span className={cn("hidden whitespace-nowrap text-[11px] sm:block", reached ? "font-medium" : "text-muted-foreground")}>{STATUS_LABEL[s]}</span>
              </div>
              {i < PIPELINE.length - 1 && <div className={cn("mx-1 mb-0 h-0.5 flex-1 sm:mb-5", i < cur ? "bg-primary" : "bg-muted")} />}
            </li>
          )
        })}
      </ol>
      {rejected && <p className="flex items-center gap-1.5 text-sm text-rose-700"><CircleX className="size-4" />Nhà tuyển dụng đã từ chối hồ sơ này. Đừng nản — xem thêm các việc phù hợp khác ở trang Tổng quan.</p>}
    </div>
  )
}
