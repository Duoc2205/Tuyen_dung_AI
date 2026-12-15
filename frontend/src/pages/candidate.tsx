import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  ArrowLeft, Bookmark, Bot, BriefcaseBusiness, CalendarClock, CalendarDays, MapPin, FileText, FileUp, Lightbulb, Search, Send, SlidersHorizontal, Sparkles, Target, Trash2, Undo2,
} from "lucide-react"
import { useEffect, useRef, useState, type DragEvent } from "react"
import { openChat } from "@/components/ChatWidget"
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom"
import { toast } from "sonner"

import {
  CompanyLogo, ConfirmButton, EmptyState, JobCard, JobMeta, Loading, PageHeader, ScoreRing, StatCard, StatusBadge,
} from "@/components/common"
import { Badge } from "@/components/ui/badge"
import { Button, buttonVariants } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { api, type CV, type Job, type JobQuery, type ParsedCV, type ScoreBreakdown } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { EDU_LABEL, PARSE_LABEL, categoryName, fmtDateTime, months, pct, timeAgo } from "@/lib/labels"
import { cn } from "@/lib/utils"

const latestDoneCV = (cvs?: CV[]) => cvs?.find((c) => c.parse_status === "done")

// ---------------- Tổng quan ứng viên ----------------
export function CandidateDashboard() {
  const { user } = useAuth()
  const cvs = useQuery({ queryKey: ["cvs"], queryFn: api.myCVs })
  const apps = useQuery({ queryKey: ["applications"], queryFn: api.myApplications })
  const cv = latestDoneCV(cvs.data)
  const recs = useQuery({ queryKey: ["match", cv?.id, 5], queryFn: () => api.matchJobs(cv!.id, 5), enabled: !!cv })
  const upcoming = (apps.data ?? []).filter((a) => a.status === "interview" && a.interview_at && new Date(a.interview_at) > new Date())
    .sort((a, b) => a.interview_at!.localeCompare(b.interview_at!))
  const count = (s: string[]) => apps.data?.filter((a) => s.includes(a.status)).length ?? 0
  return (
    <>
      <PageHeader title={`Xin chào, ${user?.full_name}`} description="Theo dõi CV, việc làm được gợi ý và tiến trình ứng tuyển của bạn." />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard icon={FileText} label="CV đã phân tích" value={cvs.data?.filter((c) => c.parse_status === "done").length ?? 0} />
        <StatCard icon={Send} label="Đã ứng tuyển" value={apps.data?.length ?? 0} tone="violet" />
        <StatCard icon={CalendarDays} label="Mời phỏng vấn" value={count(["interview"])} tone="amber" />
        <StatCard icon={Target} label="Đã nhận / mời nhận việc" value={count(["offered", "hired"])} tone="green" />
      </div>
      {upcoming.map((a) => (
        <Link key={a.id} to="/applications"
          className="flex items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm hover:bg-amber-100 dark:border-amber-900 dark:bg-amber-950/40">
          <CalendarClock className="size-5 shrink-0 text-amber-600" />
          <span>Lịch phỏng vấn <b>{a.job_title}</b>: {fmtDateTime(a.interview_at!)} · {a.interview_location}</span>
        </Link>
      ))}
      {!cvs.isLoading && !cv ? (
        <EmptyState icon={FileUp} title="Bắt đầu bằng việc tải CV của bạn"
          description="Hệ thống sẽ ẩn danh, trích xuất kỹ năng/kinh nghiệm và gợi ý việc làm phù hợp kèm giải thích."
          action={<Link to="/cvs" className={buttonVariants()}>Tải CV lên</Link>} />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader className="flex items-center justify-between">
              <div>
                <CardTitle>Việc làm phù hợp với bạn</CardTitle>
                <CardDescription>Theo CV “{cv?.filename}” · xếp hạng bằng thuật toán so khớp</CardDescription>
              </div>
              <Link to="/cvs" className={buttonVariants({ variant: "outline", size: "sm" })}>Xem tất cả</Link>
            </CardHeader>
            <CardContent className="grid gap-2">
              {recs.isLoading && <Loading />}
              {recs.data?.map(({ job, score, breakdown }) => (
                <Link key={job.id} to={`/jobs/${job.id}`} className="flex items-center gap-3 rounded-lg border p-3 transition-colors hover:bg-muted/50">
                  <ScoreRing value={score} size={48} stroke={5} />
                  <div className="grid min-w-0 flex-1">
                    <span className="truncate font-medium">{job.title}</span>
                    <span className="truncate text-sm text-muted-foreground">{breakdown.reasons[0] ?? categoryName(job.category)}</span>
                  </div>
                </Link>
              ))}
            </CardContent>
          </Card>
          <div className="grid content-start gap-6">
            <Card>
              <CardHeader><CardTitle>Nhóm ngành gợi ý</CardTitle><CardDescription>So sánh CV với các tin tuyển dụng đã biết (kNN)</CardDescription></CardHeader>
              <CardContent className="grid gap-3">
                {cv?.category_suggestions?.map((c) => (
                  <div key={c.category} className="grid gap-1">
                    <div className="flex min-w-0 justify-between gap-2 text-sm"><span className="min-w-0 truncate">{categoryName(c.category)}</span><span className="shrink-0 tabular-nums">{pct(c.score)}</span></div>
                    <div className="h-2 rounded-full bg-muted"><div className="h-2 rounded-full bg-primary" style={{ width: pct(c.score) }} /></div>
                  </div>
                ))}
              </CardContent>
            </Card>
            <Card className="bg-gradient-to-br from-primary to-indigo-600 text-primary-foreground">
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
    </>
  )
}

// ---------------- Tìm việc làm (công khai, có bộ lọc; trạng thái lọc nằm trên URL để chia sẻ được) ----------------
export function JobsPage() {
  const { user } = useAuth()
  const [params, setParams] = useSearchParams()
  const [applyJob, setApplyJob] = useState<Job | null>(null)
  const [q, setQ] = useState(params.get("q") ?? "")
  const f: JobQuery = {
    q: params.get("q") ?? "", category: params.get("category") ?? "", location: params.get("location") ?? "",
    salary_min: params.get("salary_min") ? Number(params.get("salary_min")) : undefined,
    exp_max: params.get("exp_max") ? Number(params.get("exp_max")) : undefined,
    sort: (params.get("sort") as JobQuery["sort"]) || "new", page: Number(params.get("page") ?? 1),
  }
  const set = (k: string, v: string | number | undefined) => {
    const p = new URLSearchParams(params)
    if (v === undefined || v === "" || v === "all") p.delete(k)
    else p.set(k, String(v))
    if (k !== "page") p.delete("page")
    setParams(p)
  }
  // gõ tìm kiếm: chờ người dùng dừng gõ 300 ms rồi mới gọi API
  useEffect(() => {
    const t = setTimeout(() => { if (q !== (params.get("q") ?? "")) set("q", q) }, 300)
    return () => clearTimeout(t)
  }, [q])
  const cats = useQuery({ queryKey: ["categories"], queryFn: api.categories })
  const jobs = useQuery({ queryKey: ["jobs", f], queryFn: () => api.jobs(f) })
  const pages = Math.max(1, Math.ceil((jobs.data?.total ?? 0) / 20))
  return (
    <div className={cn("grid gap-6", !user && "mx-auto max-w-6xl px-4 py-8")}>
      <PageHeader title="Việc làm" description={`${(jobs.data?.total ?? 0).toLocaleString("vi-VN")} việc làm đang tuyển`} />
      <div className="grid gap-6 lg:grid-cols-[260px_1fr]">
        <Card className="h-fit lg:sticky lg:top-20">
          <CardHeader><CardTitle className="flex items-center gap-2 text-base"><SlidersHorizontal className="size-4" />Bộ lọc</CardTitle></CardHeader>
          <CardContent className="grid gap-4">
            <div className="grid gap-1.5"><Label>Nhóm ngành</Label>
              <Select items={{ all: "Tất cả nhóm ngành", ...Object.fromEntries(cats.data?.map((c) => [c.slug, c.name]) ?? []) }} value={f.category || "all"} onValueChange={(v) => set("category", v ?? "")}>
                <SelectTrigger className="w-full min-w-0"><SelectValue className="truncate" placeholder="Tất cả" /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Tất cả nhóm ngành</SelectItem>
                  {cats.data?.map((c) => <SelectItem key={c.slug} value={c.slug}>{c.name}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-1.5"><Label htmlFor="loc">Địa điểm</Label>
              <Input id="loc" placeholder="vd: Hà Nội" defaultValue={f.location} onBlur={(e) => set("location", e.target.value.trim())}
                onKeyDown={(e) => e.key === "Enter" && set("location", e.currentTarget.value.trim())} /></div>
            <div className="grid gap-1.5"><Label>Mức lương</Label>
              <Select items={{ all: "Tất cả", ...Object.fromEntries([5, 10, 15, 20, 30].map((x) => [String(x), `Từ ${x} triệu`])) }} value={String(f.salary_min ?? "all")} onValueChange={(v) => set("salary_min", v ?? "")}>
                <SelectTrigger className="w-full min-w-0"><SelectValue className="truncate" /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Tất cả</SelectItem>
                  {[5, 10, 15, 20, 30].map((x) => <SelectItem key={x} value={String(x)}>Từ {x} triệu</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-1.5"><Label>Kinh nghiệm yêu cầu</Label>
              <Select items={{ all: "Tất cả", "0": "Không yêu cầu", "12": "Tối đa 1 năm", "36": "Tối đa 3 năm", "60": "Tối đa 5 năm" }} value={String(f.exp_max ?? "all")} onValueChange={(v) => set("exp_max", v ?? "")}>
                <SelectTrigger className="w-full min-w-0"><SelectValue className="truncate" /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Tất cả</SelectItem>
                  <SelectItem value="0">Không yêu cầu</SelectItem>
                  <SelectItem value="12">Tối đa 1 năm</SelectItem>
                  <SelectItem value="36">Tối đa 3 năm</SelectItem>
                  <SelectItem value="60">Tối đa 5 năm</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <Button variant="ghost" size="sm" onClick={() => { setQ(""); setParams(new URLSearchParams()) }}>Xóa bộ lọc</Button>
          </CardContent>
        </Card>
        <div className="grid content-start gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative min-w-60 flex-1">
              <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input className="bg-background pl-9" placeholder="Tìm theo chức danh, yêu cầu…" value={q} onChange={(e) => setQ(e.target.value)} />
            </div>
            <Select items={{ new: "Mới nhất", salary: "Lương cao nhất" }} value={f.sort ?? "new"} onValueChange={(v) => set("sort", v === "new" ? "" : (v ?? ""))}>
              <SelectTrigger className="w-44 bg-background"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="new">Mới nhất</SelectItem>
                <SelectItem value="salary">Lương cao nhất</SelectItem>
              </SelectContent>
            </Select>
          </div>
          {jobs.isLoading && <Loading />}
          {jobs.data?.items.length === 0 && <EmptyState icon={Search} title="Không tìm thấy việc làm phù hợp bộ lọc" description="Thử bỏ bớt điều kiện lọc." />}
          {jobs.data?.items.map((j) => (
            <JobCard key={j.id} job={j}
              action={user?.role === "candidate" && (
                <div className="flex shrink-0 items-center gap-1">
                  <SaveJobButton job={j} />
                  <Button size="sm" onClick={() => setApplyJob(j)}>Ứng tuyển</Button>
                </div>)} />
          ))}
          {pages > 1 && (
            <div className="flex items-center justify-center gap-2 pt-2">
              <Button variant="outline" size="sm" disabled={(f.page ?? 1) <= 1} onClick={() => set("page", (f.page ?? 1) - 1)}>Trước</Button>
              <span className="text-sm tabular-nums">Trang {f.page}/{pages}</span>
              <Button variant="outline" size="sm" disabled={(f.page ?? 1) >= pages} onClick={() => set("page", (f.page ?? 1) + 1)}>Sau</Button>
            </div>
          )}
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
      <PageHeader title="Việc đã lưu" description="Các tin bạn đánh dấu để xem lại. Lưu tin không gửi hồ sơ cho nhà tuyển dụng." />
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
                {j.is_open
                  ? <Button size="sm" onClick={() => setApplyJob(j)}>Ứng tuyển</Button>
                  : <Badge variant="destructive">Đã đóng</Badge>}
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
  const similar = useQuery({ queryKey: ["similar", id], queryFn: () => api.similarJobs(id) })
  const cvs = useQuery({ queryKey: ["cvs"], queryFn: api.myCVs, enabled: user?.role === "candidate" })
  const apps = useQuery({ queryKey: ["applications"], queryFn: api.myApplications, enabled: user?.role === "candidate" })
  const cv = latestDoneCV(cvs.data)
  const fit = useQuery({ queryKey: ["fit", id, cv?.id], queryFn: () => api.matchJob(id, cv!.id), enabled: !!cv })
  const applied = apps.data?.find((a) => a.job_id === id)
  if (job.isLoading) return <Loading />
  if (!job.data) return <EmptyState title="Không tìm thấy tin tuyển dụng" />
  const j = job.data
  return (
    <div className={cn("grid gap-6", !user && "mx-auto max-w-6xl px-4 py-8")}>
      <button type="button" onClick={() => nav(-1)} className="flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" />Quay lại
      </button>
      <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
        <div className="grid content-start gap-6">
          <Card>
            <CardContent className="grid gap-4">
              <div className="flex gap-4">
                <CompanyLogo name={j.company_name} className="size-16 text-lg" />
                <div className="grid gap-1">
                  <h1 className="text-2xl font-semibold tracking-tight">{j.title}</h1>
                  <p className="text-muted-foreground">{j.company_name ?? "Nhà tuyển dụng trên VietJobs"}</p>
                </div>
              </div>
              <JobMeta job={j} />
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="outline">{categoryName(j.category)}</Badge>
                {!j.is_open && <Badge variant="destructive">Đã đóng</Badge>}
                <span className="text-xs text-muted-foreground">Đăng {timeAgo(j.created_at)}</span>
              </div>
              {user?.role === "candidate" && (
                <div className="flex flex-wrap items-center gap-2">
                  {applied
                    ? <div className="flex items-center gap-2 text-sm">Bạn đã ứng tuyển · <StatusBadge status={applied.status} /></div>
                    : <Button size="lg" disabled={!j.is_open} onClick={() => setApplying(true)}>Ứng tuyển ngay</Button>}
                  <SaveJobButton job={j} withLabel />
                </div>)}
              {!user && <Link to="/login" className={cn(buttonVariants({ size: "lg" }), "w-fit")}>Đăng nhập để ứng tuyển</Link>}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Kỹ năng yêu cầu</CardTitle></CardHeader>
            <CardContent className="flex flex-wrap gap-1.5">
              {j.skills.length ? j.skills.map((s) => <Badge key={s} variant="secondary">{s}</Badge>) : <span className="text-sm text-muted-foreground">Không ghi</span>}
            </CardContent>
          </Card>
          {j.description && <TextSection title="Mô tả công việc" text={j.description} />}
          {j.requirements && <TextSection title="Yêu cầu ứng viên" text={j.requirements} />}
        </div>
        <div className="grid content-start gap-6">
          {user?.role === "candidate" && (
            <Card>
              <CardHeader><CardTitle className="flex items-center gap-2"><Sparkles className="size-4 text-primary" />Mức phù hợp với CV của bạn</CardTitle></CardHeader>
              <CardContent>
                {!cv ? <p className="text-sm text-muted-foreground">Tải CV để xem mức phù hợp. <Link to="/cvs" className="text-primary hover:underline">Tải CV</Link></p>
                  : fit.data ? <FitPanel b={fit.data.breakdown} /> : <Loading />}
              </CardContent>
            </Card>
          )}
          <Card>
            <CardHeader><CardTitle>Việc làm tương tự</CardTitle></CardHeader>
            <CardContent className="grid gap-1">
              {similar.data?.length === 0 && <p className="text-sm text-muted-foreground">Chưa có.</p>}
              {similar.data?.map((s) => (
                <Link key={s.id} to={`/jobs/${s.id}`} className="grid rounded-md p-2 hover:bg-muted">
                  <span className="line-clamp-1 text-sm font-medium">{s.title}</span>
                  <span className="line-clamp-1 text-xs text-muted-foreground">{s.location || categoryName(s.category)}</span>
                </Link>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>
      <ApplyDialog job={applying ? j : null} onClose={() => setApplying(false)} />
    </div>
  )
}

function TextSection({ title, text }: { title: string; text: string }) {
  return (
    <Card>
      <CardHeader><CardTitle>{title}</CardTitle></CardHeader>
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
      qc.invalidateQueries({ queryKey: ["applications"] })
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
  const upload = useMutation({
    mutationFn: api.uploadCV,
    onSuccess: () => {
      toast("Đã tải lên, đang phân tích…")
      setFile(null)
      if (fileRef.current) fileRef.current.value = ""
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
      <PageHeader title="CV của tôi" description="Thông tin cá nhân (họ tên, email, SĐT, địa chỉ…) được ẩn danh trước khi phân tích và trước khi gửi tới AI." />
      <Card>
        <CardContent>
          <div onDragOver={(e) => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)} onDrop={onDrop}
            className={cn("grid justify-items-center gap-3 rounded-xl border-2 border-dashed p-8 text-center transition-colors",
              drag ? "border-primary bg-accent/50" : "border-border")}>
            <div className="grid size-12 place-items-center rounded-full bg-primary/10 text-primary"><FileUp className="size-6" /></div>
            <div>
              <p className="font-medium">Kéo thả CV vào đây hoặc chọn file</p>
              <p className="text-sm text-muted-foreground">PDF, Word (DOCX) hoặc ảnh scan (PNG/JPG), tối đa 10 MB</p>
            </div>
            <div className="flex flex-wrap items-center justify-center gap-2">
              <Input ref={fileRef} type="file" accept=".pdf,.docx,.png,.jpg,.jpeg" className="max-w-xs"
                onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
              <Button disabled={upload.isPending || !file} onClick={() => file && upload.mutate(file)}>
                {upload.isPending ? "Đang tải…" : "Tải lên"}
              </Button>
            </div>
            {file && <p className="text-sm text-muted-foreground">Đã chọn: {file.name}</p>}
          </div>
        </CardContent>
      </Card>
      {cvs.data?.length === 0 && <EmptyState icon={FileText} title="Chưa có CV nào" description="Tải CV đầu tiên để nhận gợi ý việc làm." />}
      {cvs.data?.map((cv) => <CVCard key={cv.id} cv={cv} />)}
    </>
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
  const tone = cv.parse_status === "failed" ? "destructive" : cv.parse_status === "done" ? "default" : "secondary"
  return (
    <Card>
      <CardHeader className="flex items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3">
          <div className="grid size-10 shrink-0 place-items-center rounded-lg bg-muted"><FileText className="size-5 text-muted-foreground" /></div>
          <div className="min-w-0">
            <CardTitle className="truncate text-base">{cv.filename}</CardTitle>
            <CardDescription>Tải lên {timeAgo(cv.created_at)}</CardDescription>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <Badge variant={tone}>{PARSE_LABEL[cv.parse_status]}</Badge>
          <ConfirmButton title="Xóa CV này?" confirmLabel="Xóa CV" busy={del.isPending} onConfirm={() => del.mutate()}
            description={<>File gốc “{cv.filename}”, nội dung đã trích xuất và hội thoại với trợ lý về CV này sẽ bị xóa vĩnh viễn.</>}
            trigger={<Button size="icon-sm" variant="ghost" aria-label="Xóa CV" title="Xóa CV" className="text-muted-foreground hover:text-destructive"><Trash2 /></Button>} />
        </div>
      </CardHeader>
      <CardContent className="grid gap-4 text-sm">
        {cv.parse_error && <p className="text-destructive">{cv.parse_error}</p>}
        {p && (
          <div className="grid gap-3">
            <div className="grid gap-3 sm:grid-cols-3">
              <Info label="Chức danh" value={p.title ?? "—"} />
              <Info label="Học vấn" value={EDU_LABEL[p.education_level ?? ""] ?? "—"} />
              <Info label="Kinh nghiệm" value={months(p.total_experience_months)} />
            </div>
            <div className="flex flex-wrap items-center gap-1"><b className="mr-1">Kỹ năng:</b>{p.technical_skills.map((s) => (
              <Badge key={s} variant="secondary" title={quote(p, "technical_skills", s)}>{s}</Badge>
            ))}</div>
            {p.languages.length > 0 && <p><b>Ngoại ngữ:</b> {p.languages.join(", ")}</p>}
            <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <Lightbulb className="size-3.5" />
              Phân tích bằng {cv.parse_method === "llm" ? "AI (mỗi thông tin kèm câu trích dẫn từ CV — rê chuột lên kỹ năng để xem)" : "bộ quy tắc"}
              {p.dropped?.length ? ` · đã loại ${p.dropped.length} thông tin không tìm thấy trong CV` : ""}
            </p>
          </div>
        )}
        {cv.category_suggestions && (
          <div className="flex flex-wrap items-center gap-2"><b>Nhóm ngành phù hợp:</b>
            {cv.category_suggestions.map((c) => <Badge key={c.category} variant="outline">{categoryName(c.category)} · {pct(c.score)}</Badge>)}
          </div>
        )}
        {cv.parse_status === "done" && <Recommendations cvId={cv.id} />}
      </CardContent>
    </Card>
  )
}

function Info({ label, value }: { label: string; value: string }) {
  return <div className="rounded-lg bg-muted/60 p-3"><div className="text-xs text-muted-foreground">{label}</div><div className="font-medium">{value}</div></div>
}

// Gợi ý việc làm cho một CV: truy hồi bằng vector (pgvector) rồi xếp hạng lại bằng điểm thuật toán
function Recommendations({ cvId }: { cvId: number }) {
  const [open, setOpen] = useState(false)
  const [applyJob, setApplyJob] = useState<Job | null>(null)
  const recs = useQuery({ queryKey: ["match", cvId, 10], queryFn: () => api.matchJobs(cvId), enabled: open })
  if (!open) return <Button variant="outline" className="w-fit" onClick={() => setOpen(true)}><Sparkles />Gợi ý việc làm phù hợp</Button>
  return (
    <div className="grid gap-3 border-t pt-4">
      <b>Việc làm phù hợp nhất</b>
      {recs.isLoading && <Loading label="Đang tìm việc làm phù hợp…" />}
      {recs.error && <p className="text-destructive">{recs.error.message}</p>}
      {recs.data?.length === 0 && <p className="text-muted-foreground">Chưa có tin tuyển dụng phù hợp.</p>}
      {recs.data?.map(({ job, score, breakdown }) => (
        <div key={job.id} className="flex items-start gap-3 rounded-lg border p-3">
          <ScoreRing value={score} size={52} stroke={5} />
          <div className="grid min-w-0 flex-1 gap-1">
            <Link to={`/jobs/${job.id}`} className="font-medium hover:text-primary">{job.title}</Link>
            <span className="text-muted-foreground">{categoryName(job.category)} · {breakdown.reasons.join(" · ")}</span>
            {breakdown.missing_skills.length > 0 && (
              <span className="text-xs text-muted-foreground">Còn thiếu: {breakdown.missing_skills.slice(0, 6).join(", ")}</span>
            )}
          </div>
          <Button size="sm" onClick={() => setApplyJob(job)}>Ứng tuyển</Button>
        </div>
      ))}
      <ApplyDialog job={applyJob} onClose={() => setApplyJob(null)} />
    </div>
  )
}

function quote(p: ParsedCV, field: string, value: string) {
  return p.evidence?.[field]?.find((e) => e.value === value)?.evidence
}

// ---------------- Việc đã ứng tuyển ----------------
export function ApplicationsPage() {
  const qc = useQueryClient()
  const apps = useQuery({ queryKey: ["applications"], queryFn: api.myApplications })
  const withdraw = useMutation({
    mutationFn: api.withdrawApplication,
    onSuccess: () => { toast.success("Đã rút hồ sơ"); qc.invalidateQueries({ queryKey: ["applications"] }) },
    onError: (e) => toast.error(e.message),
  })
  return (
    <>
      <PageHeader title="Việc đã ứng tuyển" description="Trạng thái hồ sơ được cập nhật theo thời gian thực khi nhà tuyển dụng xử lý." />
      {apps.isLoading && <Loading />}
      {apps.data?.length === 0 ? (
        <EmptyState icon={BriefcaseBusiness} title="Bạn chưa ứng tuyển vị trí nào"
          action={<Link to="/jobs" className={buttonVariants()}>Tìm việc làm</Link>} />
      ) : apps.data && (
        <Card className="py-0">
          <Table>
            <TableHeader>
              <TableRow><TableHead className="pl-4">Vị trí</TableHead><TableHead>Mức phù hợp</TableHead><TableHead>Trạng thái</TableHead><TableHead>Ngày nộp</TableHead><TableHead /></TableRow>
            </TableHeader>
            <TableBody>
              {apps.data.map((a) => (
                <TableRow key={a.id}>
                  <TableCell className="pl-4">
                    <Link to={`/jobs/${a.job_id}`} className="font-medium hover:text-primary">{a.job_title ?? `Tin #${a.job_id}`}</Link>
                    <div className="text-xs text-muted-foreground">{a.company_name ?? "VietJobs"}</div>
                  </TableCell>
                  <TableCell><ScoreRing value={a.score} size={36} stroke={4} /></TableCell>
                  <TableCell>
                    <StatusBadge status={a.status} />
                    {a.interview_at && a.status === "interview" && (
                      <div className="mt-1.5 grid gap-0.5 text-xs">
                        <span className="flex items-center gap-1 font-medium"><CalendarClock className="size-3.5" />{fmtDateTime(a.interview_at)}</span>
                        <span className="flex max-w-64 items-start gap-1 break-all text-muted-foreground"><MapPin className="mt-0.5 size-3.5 shrink-0" />
                          {/^https?:\/\//.test(a.interview_location ?? "")
                            ? <a href={a.interview_location!} target="_blank" rel="noreferrer" className="text-primary hover:underline">{a.interview_location}</a>
                            : a.interview_location}
                        </span>
                      </div>
                    )}
                  </TableCell>
                  <TableCell className="text-muted-foreground">{new Date(a.created_at).toLocaleDateString("vi-VN")}</TableCell>
                  <TableCell className="pr-4 text-right">
                    {a.status !== "hired" && (
                      <ConfirmButton title="Rút hồ sơ ứng tuyển?" confirmLabel="Rút hồ sơ" busy={withdraw.isPending}
                        description={<>Hồ sơ ứng tuyển “{a.job_title}” sẽ bị xóa khỏi danh sách của nhà tuyển dụng. Bạn có thể ứng tuyển lại sau.</>}
                        onConfirm={() => withdraw.mutate(a.id)}
                        trigger={<Button size="sm" variant="ghost" className="text-muted-foreground"><Undo2 />Rút hồ sơ</Button>} />
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Card>
      )}
    </>
  )
}
