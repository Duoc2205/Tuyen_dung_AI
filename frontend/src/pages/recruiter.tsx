import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  ArrowLeft, BriefcaseBusiness, CalendarClock, CalendarDays, Download, MapPin, EyeOff, Info, KanbanSquare, List, Mail, Pencil, Plus, Trophy, UserRound, Users,
} from "lucide-react"
import { useEffect, useState, type FormEvent } from "react"
import { Link, useParams } from "react-router-dom"
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"
import { toast } from "sonner"

import { EmptyState, Loading, PageHeader, ScoreRing, StatCard, StatusBadge } from "@/components/common"
import { Badge } from "@/components/ui/badge"
import { Button, buttonVariants } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Textarea } from "@/components/ui/textarea"
import { api, type AppStatus, type Application, type Job, type JobInput } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import {
  EDU_LABEL, PART_LABEL, STATUS_LABEL, STATUS_ORDER, categoryName, fmtDateTime, months, pct, salary, timeAgo,
} from "@/lib/labels"
import { cn } from "@/lib/utils"

const EMPTY: JobInput = { title: "", category: null, description: "", requirements: "", skills: [], edu_min: "khong_yeu_cau",
  exp_months: 0, location: "", salary_min: null, salary_max: null, is_open: true }

function StatusSelect({ value, onChange, className }: { value: AppStatus; onChange: (s: AppStatus) => void; className?: string }) {
  return (
    <Select items={STATUS_LABEL} value={value} onValueChange={(s) => s && onChange(s as AppStatus)}>
      <SelectTrigger className={cn("w-44", className)}><SelectValue /></SelectTrigger>
      <SelectContent>{STATUS_ORDER.map((k) => <SelectItem key={k} value={k}>{STATUS_LABEL[k]}</SelectItem>)}</SelectContent>
    </Select>
  )
}

// ---------------- Tổng quan nhà tuyển dụng ----------------
export function RecruiterDashboard() {
  const s = useQuery({ queryKey: ["recruiter-summary"], queryFn: api.recruiterSummary })
  const d = s.data
  const chart = d?.per_job.filter((j) => j.applicants > 0).slice(0, 8).map((j) => ({ name: j.title.slice(0, 22), value: j.applicants })) ?? []
  return (
    <>
      <PageHeader title="Tổng quan tuyển dụng" description="Số liệu của công ty bạn. Ứng viên được xếp hạng bằng thuật toán — quyết định cuối cùng thuộc về bạn."
        actions={<Link to="/recruiter/jobs?new=1" className={buttonVariants()}><Plus />Đăng tin mới</Link>} />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard icon={BriefcaseBusiness} label="Tin đang mở" value={d?.jobs_open ?? 0} hint={`${d?.jobs_total ?? 0} tin đã đăng`} />
        <StatCard icon={Users} label="Tổng hồ sơ" value={d?.applicants ?? 0} hint={`${d?.new_7d ?? 0} hồ sơ trong 7 ngày`} tone="violet" />
        <StatCard icon={CalendarDays} label="Đang phỏng vấn" value={d?.by_status.interview ?? 0} tone="amber" />
        <StatCard icon={Trophy} label="Đã tuyển" value={d?.by_status.hired ?? 0} tone="green" />
      </div>
      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <CardHeader><CardTitle>Hồ sơ theo tin tuyển dụng</CardTitle></CardHeader>
          <CardContent className="h-72">
            {chart.length === 0 ? <EmptyState title="Chưa có hồ sơ ứng tuyển" /> : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chart} layout="vertical" margin={{ left: 20 }}>
                  <CartesianGrid horizontal={false} strokeOpacity={0.3} />
                  <XAxis type="number" allowDecimals={false} fontSize={12} />
                  <YAxis type="category" dataKey="name" width={150} fontSize={12} />
                  <Tooltip />
                  <Bar dataKey="value" name="Hồ sơ" fill="var(--color-chart-1)" radius={4} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Quy trình tuyển dụng</CardTitle><CardDescription>Số hồ sơ ở từng giai đoạn</CardDescription></CardHeader>
          <CardContent className="grid gap-3">
            {STATUS_ORDER.map((k) => {
              const n = d?.by_status[k] ?? 0
              return (
                <div key={k} className="grid gap-1">
                  <div className="flex justify-between text-sm"><StatusBadge status={k} /><span className="tabular-nums">{n}</span></div>
                  <div className="h-1.5 rounded-full bg-muted"><div className="h-1.5 rounded-full bg-primary" style={{ width: `${d?.applicants ? (n / d.applicants) * 100 : 0}%` }} /></div>
                </div>
              )
            })}
          </CardContent>
        </Card>
      </div>
      <Card>
        <CardHeader><CardTitle>Hồ sơ mới nhất</CardTitle></CardHeader>
        <CardContent className="grid gap-1">
          {d?.recent.length === 0 && <p className="text-sm text-muted-foreground">Chưa có hồ sơ.</p>}
          {d?.recent.map((a) => (
            <Link key={a.id} to={`/recruiter/applications/${a.id}`} className="flex items-center gap-3 rounded-lg p-2 hover:bg-muted">
              <ScoreRing value={a.score} size={40} stroke={4} />
              <div className="grid min-w-0 flex-1">
                <span className="truncate text-sm font-medium">Ứng viên ẩn danh #{a.id}</span>
                <span className="truncate text-xs text-muted-foreground">{a.job_title} · {timeAgo(a.created_at)}</span>
              </div>
              <StatusBadge status={a.status} />
            </Link>
          ))}
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle className="flex items-center gap-2"><CalendarClock className="size-4" />Lịch phỏng vấn sắp tới</CardTitle></CardHeader>
        <CardContent className="grid gap-1">
          {d?.upcoming_interviews.length === 0 && <p className="text-sm text-muted-foreground">Chưa có lịch hẹn nào.</p>}
          {d?.upcoming_interviews.map((a) => (
            <Link key={a.id} to={`/recruiter/applications/${a.id}`} className="flex items-center gap-3 rounded-lg p-2 hover:bg-muted">
              <div className="grid min-w-0 flex-1">
                <span className="truncate text-sm font-medium">{fmtDateTime(a.interview_at!)}</span>
                <span className="truncate text-xs text-muted-foreground">{a.job_title} · {a.interview_location}</span>
              </div>
            </Link>
          ))}
        </CardContent>
      </Card>
    </>
  )
}

// ---------------- Tin tuyển dụng của công ty ----------------
export function MyJobsPage() {
  const qc = useQueryClient()
  const jobs = useQuery({ queryKey: ["my-jobs"], queryFn: api.myJobs })
  const summary = useQuery({ queryKey: ["recruiter-summary"], queryFn: api.recruiterSummary })
  const [editing, setEditing] = useState<Job | "new" | null>(new URLSearchParams(location.search).has("new") ? "new" : null)
  const close = useMutation({
    mutationFn: api.closeJob,
    onSuccess: () => { toast("Đã đóng tin"); qc.invalidateQueries({ queryKey: ["my-jobs"] }) },
  })
  const stat = (id: number) => summary.data?.per_job.find((p) => p.job_id === id)
  return (
    <>
      <PageHeader title="Tin tuyển dụng" description="Quản lý tin đã đăng và xem ứng viên đã xếp hạng cho từng tin."
        actions={<Button onClick={() => setEditing("new")}><Plus />Đăng tin mới</Button>} />
      {jobs.isLoading && <Loading />}
      {jobs.data?.length === 0 && <EmptyState icon={BriefcaseBusiness} title="Chưa có tin nào" description="Đăng tin đầu tiên để nhận hồ sơ ứng viên." />}
      {!!jobs.data?.length && (
        <Card className="py-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="pl-4">Vị trí</TableHead><TableHead>Trạng thái</TableHead><TableHead>Hồ sơ</TableHead>
                <TableHead>Điểm cao nhất</TableHead><TableHead className="pr-4 text-right">Thao tác</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {jobs.data.map((j) => {
                const s = stat(j.id)
                return (
                  <TableRow key={j.id}>
                    <TableCell className="pl-4">
                      <div className="font-medium">{j.title}</div>
                      <div className="text-xs text-muted-foreground">{categoryName(j.category)} · {j.location || "—"} · {salary(j.salary_min, j.salary_max)}</div>
                    </TableCell>
                    <TableCell>{j.is_open ? <Badge className="bg-emerald-50 text-emerald-700">Đang mở</Badge> : <Badge variant="secondary">Đã đóng</Badge>}</TableCell>
                    <TableCell className="tabular-nums">{s?.applicants ?? 0}{s?.new_7d ? <span className="ml-1 text-xs text-primary">(+{s.new_7d} mới)</span> : null}</TableCell>
                    <TableCell className="tabular-nums">{s?.top_score != null ? pct(s.top_score) : "—"}</TableCell>
                    <TableCell className="pr-4">
                      <div className="flex justify-end gap-1">
                        <Link to={`/recruiter/jobs/${j.id}`} className={buttonVariants({ size: "sm" })}>Ứng viên</Link>
                        <Button size="sm" variant="outline" onClick={() => setEditing(j)}><Pencil />Sửa</Button>
                        {j.is_open && <Button size="sm" variant="ghost" onClick={() => close.mutate(j.id)}>Đóng tin</Button>}
                      </div>
                    </TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        </Card>
      )}
      <JobForm job={editing} onClose={() => setEditing(null)} />
    </>
  )
}

function JobForm({ job, onClose }: { job: Job | "new" | null; onClose: () => void }) {
  const qc = useQueryClient()
  const cats = useQuery({ queryKey: ["categories"], queryFn: api.categories })
  const [v, setV] = useState<JobInput>(EMPTY)
  useEffect(() => {
    setV(job && job !== "new" ? { ...job } : EMPTY)
  }, [job])
  const save = useMutation({
    mutationFn: () => (job && job !== "new" ? api.updateJob(job.id, v) : api.createJob(v)),
    onSuccess: () => {
      toast.success(job === "new" ? "Đã đăng tin" : "Đã lưu tin · điểm các hồ sơ đã nộp được chấm lại theo yêu cầu mới")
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
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader><DialogTitle>{job === "new" ? "Đăng tin mới" : "Sửa tin"}</DialogTitle></DialogHeader>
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
            <div className="grid gap-1.5"><Label>Địa điểm</Label><Input value={v.location ?? ""} onChange={(e) => set("location", e.target.value)} /></div>
            <div className="grid gap-1.5"><Label>Lương từ (triệu/tháng)</Label>
              <Input type="number" min={0} value={v.salary_min ?? ""} onChange={(e) => set("salary_min", num(e.target.value))} /></div>
            <div className="grid gap-1.5"><Label>Lương đến (triệu/tháng)</Label>
              <Input type="number" min={0} value={v.salary_max ?? ""} onChange={(e) => set("salary_max", num(e.target.value))} /></div>
          </div>
          <div className="grid gap-1.5"><Label>Kỹ năng yêu cầu (cách nhau bởi dấu phẩy)</Label>
            <Input value={v.skills.join(", ")} onChange={(e) => set("skills", e.target.value.split(",").map((s) => s.trim()).filter(Boolean))} /></div>
          <div className="grid gap-1.5"><Label>Yêu cầu ứng viên</Label><Textarea rows={4} value={v.requirements} onChange={(e) => set("requirements", e.target.value)} /></div>
          <div className="grid gap-1.5"><Label>Mô tả công việc</Label><Textarea rows={4} value={v.description} onChange={(e) => set("description", e.target.value)} /></div>
          <Button type="submit" disabled={save.isPending}>Lưu</Button>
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
  const [view, setView] = useState<"list" | "board">("list")
  const job = useQuery({ queryKey: ["job", id], queryFn: () => api.job(id) })
  const apps = useQuery({ queryKey: ["applicants", id], queryFn: () => api.jobApplications(id) })
  const upd = useMutation({
    mutationFn: ({ appId, status }: { appId: number; status: AppStatus }) => api.updateApplication(appId, { status }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["applicants", id] }); qc.invalidateQueries({ queryKey: ["recruiter-summary"] }) },
  })
  useEffect(() => {
    if (!socket) return
    const h = () => qc.invalidateQueries({ queryKey: ["applicants", id] })
    socket.on("new_application", h)
    return () => { socket.off("new_application", h) }
  }, [socket, qc, id])
  const move = (appId: number, status: AppStatus) => upd.mutate({ appId, status })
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
          </div>
        </>} />
      <div className="flex items-start gap-2 rounded-lg border bg-background p-3 text-sm text-muted-foreground">
        <EyeOff className="mt-0.5 size-4 shrink-0" />
        Hồ sơ được ẩn danh khi sàng lọc để giảm thiên kiến. Họ tên và email ứng viên hiện khi bạn chuyển hồ sơ sang “Phỏng vấn”.
      </div>
      {apps.isLoading && <Loading />}
      {apps.data?.length === 0 && <EmptyState icon={Users} title="Chưa có ứng viên" description="Ứng viên mới sẽ hiện ở đây ngay khi nộp hồ sơ." />}
      {!!apps.data?.length && (view === "list"
        ? <div className="grid gap-3">{apps.data.map((a, i) => <ApplicantRow key={a.id} a={a} rank={i + 1} onMove={move} />)}</div>
        : <Board apps={apps.data} onMove={move} />)}
    </>
  )
}

function ApplicantRow({ a, rank, onMove }: { a: Application; rank: number; onMove: (id: number, s: AppStatus) => void }) {
  const b = a.score_breakdown
  return (
    <Card>
      <CardContent className="flex flex-wrap items-center gap-4">
        <span className="grid size-8 place-items-center rounded-full bg-muted text-sm font-semibold">#{rank}</span>
        <ScoreRing value={a.score} />
        <div className="grid min-w-0 flex-1 gap-1">
          <Link to={`/recruiter/applications/${a.id}`} className="font-medium hover:text-primary">#{rank} · Ứng viên ẩn danh #{a.id}</Link>
          <span className="text-sm text-muted-foreground">{b?.reasons.join(" · ")}</span>
          {b && (
            <div className="flex flex-wrap gap-1">
              {b.matched_skills.slice(0, 8).map((s) => <Badge key={s} className="bg-emerald-50 text-emerald-700">{s}</Badge>)}
              {b.missing_skills.slice(0, 5).map((s) => <Badge key={s} variant="outline" className="text-muted-foreground line-through">{s}</Badge>)}
            </div>
          )}
        </div>
        <div className="flex items-center gap-2">
          <StatusSelect value={a.status} onChange={(s) => onMove(a.id, s)} />
          <Link to={`/recruiter/applications/${a.id}`} className={buttonVariants({ variant: "outline", size: "sm" })}>Chi tiết</Link>
        </div>
      </CardContent>
    </Card>
  )
}

function Board({ apps, onMove }: { apps: Application[]; onMove: (id: number, s: AppStatus) => void }) {
  const [dragId, setDragId] = useState<number | null>(null)
  const rank = new Map(apps.map((a, i) => [a.id, i + 1]))
  return (
    <div className="grid grid-flow-col auto-cols-[minmax(220px,1fr)] gap-3 overflow-x-auto pb-2">
      {STATUS_ORDER.map((st) => {
        const col = apps.filter((a) => a.status === st)
        return (
          <div key={st} className="grid content-start gap-2 rounded-xl bg-muted/60 p-2"
            onDragOver={(e) => e.preventDefault()}
            onDrop={() => { if (dragId != null) onMove(dragId, st); setDragId(null) }}>
            <div className="flex items-center justify-between px-1 py-1"><StatusBadge status={st} /><span className="text-xs text-muted-foreground">{col.length}</span></div>
            {col.map((a) => (
              <div key={a.id} draggable onDragStart={() => setDragId(a.id)}
                className="grid cursor-grab gap-2 rounded-lg border bg-background p-3 shadow-xs active:cursor-grabbing">
                <div className="flex items-center gap-2">
                  <ScoreRing value={a.score} size={36} stroke={4} />
                  <Link to={`/recruiter/applications/${a.id}`} className="text-sm font-medium hover:text-primary">#{rank.get(a.id)} · Ứng viên #{a.id}</Link>
                </div>
                <div className="flex flex-wrap gap-1">{a.score_breakdown?.matched_skills.slice(0, 3).map((s) => <Badge key={s} variant="secondary">{s}</Badge>)}</div>
              </div>
            ))}
            {col.length === 0 && <p className="px-1 py-4 text-center text-xs text-muted-foreground">Kéo thả hồ sơ vào đây</p>}
          </div>
        )
      })}
    </div>
  )
}

// ---------------- Lịch phỏng vấn của một hồ sơ ----------------
// ISO -> giá trị cho <input type="datetime-local"> theo giờ máy người dùng
const toLocalInput = (iso: string) => {
  const t = new Date(iso)
  return new Date(t.getTime() - t.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}

function InterviewCard({ app }: { app: Application }) {
  const qc = useQueryClient()
  const [open, setOpen] = useState(false)
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["applicant", app.id] })
    qc.invalidateQueries({ queryKey: ["recruiter-summary"] })
  }
  const save = useMutation({
    mutationFn: (b: { at: string; location: string }) => api.scheduleInterview(app.id, b),
    onSuccess: () => { toast.success("Đã gửi lịch phỏng vấn cho ứng viên"); setOpen(false); refresh() },
    onError: (e) => toast.error(e.message),
  })
  const cancel = useMutation({
    mutationFn: () => api.cancelInterview(app.id),
    onSuccess: () => { toast.success("Đã hủy lịch phỏng vấn"); refresh() },
    onError: (e) => toast.error(e.message),
  })
  const closed = ["rejected", "hired", "offered"].includes(app.status)
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
    save.mutate({ at: new Date(f.at).toISOString(), location: f.location })
  }
  return (
    <Card>
      <CardHeader><CardTitle className="flex items-center gap-2"><CalendarClock className="size-4" />Lịch phỏng vấn</CardTitle></CardHeader>
      <CardContent className="grid gap-3 text-sm">
        {app.interview_at ? (
          <div className="grid gap-1">
            <span className="font-medium">{fmtDateTime(app.interview_at)}</span>
            <span className="flex items-start gap-1 break-all text-muted-foreground"><MapPin className="mt-0.5 size-3.5 shrink-0" />{app.interview_location}</span>
          </div>
        ) : <p className="text-muted-foreground">{closed ? "Hồ sơ đã qua vòng phỏng vấn." : "Chưa hẹn lịch. Hẹn lịch sẽ chuyển hồ sơ sang “Phỏng vấn” và báo cho ứng viên."}</p>}
        {!closed && (
          <div className="flex flex-wrap gap-2">
            <Button size="sm" onClick={() => setOpen(true)}>{app.interview_at ? "Đổi lịch" : "Hẹn phỏng vấn"}</Button>
            {app.interview_at && <Button size="sm" variant="outline" disabled={cancel.isPending} onClick={() => cancel.mutate()}>Hủy lịch</Button>}
          </div>
        )}
      </CardContent>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>{app.interview_at ? "Đổi lịch phỏng vấn" : "Hẹn phỏng vấn"}</DialogTitle></DialogHeader>
          <form className="grid gap-4" onSubmit={submit}>
            <div className="grid gap-2">
              <Label htmlFor="iv_at">Thời gian</Label>
              <Input id="iv_at" name="at" type="datetime-local" required min={toLocalInput(new Date().toISOString())}
                defaultValue={app.interview_at ? toLocalInput(app.interview_at) : ""} />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="iv_loc">Địa điểm hoặc link họp trực tuyến</Label>
              <Input id="iv_loc" name="location" required maxLength={500} placeholder="VD: Tầng 5, 12 Lê Lợi, Q.1 hoặc https://meet…"
                defaultValue={app.interview_location ?? ""} />
            </div>
            <p className="text-xs text-muted-foreground">Ứng viên nhận thông báo ngay và thấy lịch trong mục “Việc đã ứng tuyển”.</p>
            <Button type="submit" disabled={save.isPending}>Gửi lịch hẹn</Button>
          </form>
        </DialogContent>
      </Dialog>
    </Card>
  )
}

// ---------------- Hồ sơ chi tiết một ứng viên ----------------
export function ApplicantDetailPage() {
  const id = Number(useParams().id)
  const qc = useQueryClient()
  const d = useQuery({ queryKey: ["applicant", id], queryFn: () => api.applicantDetail(id) })
  const [note, setNote] = useState("")
  useEffect(() => { setNote(d.data?.application.note ?? "") }, [d.data?.application.note])
  const upd = useMutation({
    mutationFn: (b: { status?: AppStatus; note?: string }) => api.updateApplication(id, b),
    onSuccess: (_, b) => {
      toast.success(b.note !== undefined ? "Đã lưu ghi chú" : "Đã cập nhật trạng thái")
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
            <div className="flex items-center gap-2"><StatusBadge status={a.status} />{p?.title && <span className="text-sm text-muted-foreground">Chức danh trong CV: {p.title}</span>}</div>
          </div>
          <StatusSelect value={a.status} onChange={(s) => upd.mutate({ status: s })} />
        </CardContent>
      </Card>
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
                </div>
              ) : (
                <div className="grid gap-2 text-muted-foreground">
                  <p className="flex gap-2"><EyeOff className="mt-0.5 size-4 shrink-0" />Thông tin liên hệ được ẩn trong giai đoạn sàng lọc.</p>
                  <Button size="sm" onClick={() => upd.mutate({ status: "interview" })}>Mời phỏng vấn</Button>
                </div>
              )}
            </CardContent>
          </Card>
          <InterviewCard app={a} />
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
          <p className="flex gap-2 text-xs text-muted-foreground"><Info className="size-3.5 shrink-0" />Điểm chỉ mang tính hỗ trợ sàng lọc. Hệ thống không tự loại hay tuyển ứng viên.</p>
        </div>
      </div>
    </>
  )
}
