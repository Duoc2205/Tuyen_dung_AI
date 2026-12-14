import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useState, type FormEvent } from "react"
import { Link, useParams } from "react-router-dom"
import { toast } from "sonner"

import { Badge } from "@/components/ui/badge"
import { Button, buttonVariants } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Progress } from "@/components/ui/progress"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import { api, type AppStatus, type Job, type JobInput } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { EDU_LABEL, STATUS_LABEL, categoryName, months } from "@/lib/labels"

const EMPTY: JobInput = { title: "", category: null, description: "", requirements: "", skills: [], edu_min: "khong_yeu_cau",
  exp_months: 0, location: "", salary_min: null, salary_max: null, is_open: true }

// ---------------- Tin tuyển dụng của công ty ----------------
export function MyJobsPage() {
  const qc = useQueryClient()
  const jobs = useQuery({ queryKey: ["my-jobs"], queryFn: api.myJobs })
  const [editing, setEditing] = useState<Job | "new" | null>(null)
  const close = useMutation({
    mutationFn: api.closeJob,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["my-jobs"] }),
  })
  return (
    <div className="grid gap-4">
      <div className="flex justify-between">
        <h1 className="text-xl font-semibold">Tin tuyển dụng</h1>
        <Button onClick={() => setEditing("new")}>Đăng tin mới</Button>
      </div>
      {jobs.data?.length === 0 && <p className="text-muted-foreground">Chưa có tin nào.</p>}
      {jobs.data?.map((j) => (
        <Card key={j.id}>
          <CardHeader className="flex-row items-center justify-between">
            <div>
              <CardTitle className="text-base">{j.title}</CardTitle>
              <p className="text-sm text-muted-foreground">{categoryName(j.category)} · {j.is_open ? "Đang mở" : "Đã đóng"}</p>
            </div>
            <div className="flex gap-2">
              <Link to={`/recruiter/jobs/${j.id}`} className={buttonVariants({ size: "sm" })}>Ứng viên</Link>
              <Button size="sm" variant="outline" onClick={() => setEditing(j)}>Sửa</Button>
              {j.is_open && <Button size="sm" variant="ghost" onClick={() => close.mutate(j.id)}>Đóng tin</Button>}
            </div>
          </CardHeader>
        </Card>
      ))}
      <JobForm job={editing} onClose={() => setEditing(null)} />
    </div>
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
    onSuccess: () => { toast.success("Đã lưu tin"); qc.invalidateQueries({ queryKey: ["my-jobs"] }); onClose() },
    onError: (e) => toast.error(e.message),
  })
  const set = <K extends keyof JobInput>(k: K, val: JobInput[K]) => setV((p) => ({ ...p, [k]: val }))
  const submit = (e: FormEvent) => { e.preventDefault(); save.mutate() }
  return (
    <Dialog open={!!job} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl">
        <DialogHeader><DialogTitle>{job === "new" ? "Đăng tin mới" : "Sửa tin"}</DialogTitle></DialogHeader>
        <form onSubmit={submit} className="grid gap-3">
          <div className="grid gap-1.5"><Label>Chức danh</Label><Input required value={v.title} onChange={(e) => set("title", e.target.value)} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-1.5"><Label>Nhóm ngành</Label>
              <Select value={v.category ?? ""} onValueChange={(x) => set("category", x)}>
                <SelectTrigger><SelectValue placeholder="Chọn" /></SelectTrigger>
                <SelectContent>{cats.data?.map((c) => <SelectItem key={c.slug} value={c.slug}>{c.name}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div className="grid gap-1.5"><Label>Học vấn tối thiểu</Label>
              <Select value={v.edu_min} onValueChange={(x) => x && set("edu_min", x)}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>{Object.entries(EDU_LABEL).map(([k, l]) => <SelectItem key={k} value={k}>{l}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div className="grid gap-1.5"><Label>Kinh nghiệm tối thiểu (tháng)</Label>
              <Input type="number" min={0} value={v.exp_months} onChange={(e) => set("exp_months", Number(e.target.value))} /></div>
            <div className="grid gap-1.5"><Label>Địa điểm</Label><Input value={v.location ?? ""} onChange={(e) => set("location", e.target.value)} /></div>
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

// ---------------- Ứng viên của một tin, đã xếp hạng ----------------
export function ApplicantsPage() {
  const id = Number(useParams().id)
  const qc = useQueryClient()
  const { socket } = useAuth()
  const job = useQuery({ queryKey: ["job", id], queryFn: () => api.job(id) })
  const apps = useQuery({ queryKey: ["applicants", id], queryFn: () => api.jobApplications(id) })
  const upd = useMutation({
    mutationFn: ({ appId, status }: { appId: number; status: AppStatus }) => api.updateApplication(appId, { status }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["applicants", id] }),
  })
  useEffect(() => {
    if (!socket) return
    const h = () => qc.invalidateQueries({ queryKey: ["applicants", id] })
    socket.on("new_application", h)
    return () => { socket.off("new_application", h) }
  }, [socket, qc, id])
  return (
    <div className="grid gap-4">
      <div>
        <h1 className="text-xl font-semibold">{job.data?.title}</h1>
        <p className="text-sm text-muted-foreground">Ứng viên xếp theo mức phù hợp. Điểm do thuật toán tính trên kỹ năng, học vấn, kinh nghiệm — AI không quyết định tuyển hay loại.</p>
      </div>
      {apps.data?.length === 0 && <p className="text-muted-foreground">Chưa có ứng viên.</p>}
      {apps.data?.map((a, i) => {
        const b = a.score_breakdown
        return (
          <Card key={a.id}>
            <CardHeader className="flex-row items-center justify-between gap-4">
              <CardTitle className="text-base">#{i + 1} · Ứng viên {a.candidate_id}</CardTitle>
              <div className="flex w-64 items-center gap-2">
                <Progress value={(a.score ?? 0) * 100} />
                <span className="w-12 text-right text-sm font-medium">{Math.round((a.score ?? 0) * 100)}%</span>
              </div>
              <Select value={a.status} onValueChange={(s) => s && upd.mutate({ appId: a.id, status: s as AppStatus })}>
                <SelectTrigger className="w-44"><SelectValue /></SelectTrigger>
                <SelectContent>{Object.entries(STATUS_LABEL).map(([k, l]) => <SelectItem key={k} value={k}>{l}</SelectItem>)}</SelectContent>
              </Select>
            </CardHeader>
            {b && (
              <CardContent className="grid gap-2 text-sm">
                <ul className="list-disc pl-5 text-muted-foreground">{b.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
                <div className="flex flex-wrap gap-1">
                  {b.matched_skills.map((s) => <Badge key={s}>{s}</Badge>)}
                  {b.missing_skills.map((s) => <Badge key={s} variant="outline" className="text-muted-foreground line-through">{s}</Badge>)}
                </div>
                <p className="text-muted-foreground">Học vấn: {EDU_LABEL[b.cv_education ?? ""] ?? "—"} · Kinh nghiệm: {months(b.cv_experience_months)}</p>
              </CardContent>
            )}
          </Card>
        )
      })}
    </div>
  )
}
