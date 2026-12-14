import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Separator } from "@/components/ui/separator"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { api, type Job, type ParsedCV } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { EDU_LABEL, PARSE_LABEL, STATUS_LABEL, categoryName, months } from "@/lib/labels"

// ---------------- Việc làm (công khai; ứng viên có nút ứng tuyển) ----------------
export function JobsPage() {
  const { user } = useAuth()
  const [q, setQ] = useState("")
  const [category, setCategory] = useState("")
  const [page, setPage] = useState(1)
  const [applyJob, setApplyJob] = useState<Job | null>(null)
  const cats = useQuery({ queryKey: ["categories"], queryFn: api.categories })
  const jobs = useQuery({ queryKey: ["jobs", q, category, page], queryFn: () => api.jobs({ q, category, page }) })
  const pages = Math.max(1, Math.ceil((jobs.data?.total ?? 0) / 20))
  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap gap-2">
        <Input className="max-w-sm" placeholder="Tìm theo chức danh, yêu cầu…" value={q}
          onChange={(e) => { setQ(e.target.value); setPage(1) }} />
        <Select value={category || "all"} onValueChange={(v) => { setCategory(!v || v === "all" ? "" : v); setPage(1) }}>
          <SelectTrigger className="w-72"><SelectValue placeholder="Nhóm ngành" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Tất cả nhóm ngành</SelectItem>
            {cats.data?.map((c) => <SelectItem key={c.slug} value={c.slug}>{c.name}</SelectItem>)}
          </SelectContent>
        </Select>
        <span className="ml-auto self-center text-sm text-muted-foreground">{jobs.data?.total ?? 0} tin</span>
      </div>
      {jobs.data?.items.map((j) => (
        <Card key={j.id}>
          <CardHeader className="flex-row items-start justify-between gap-4">
            <div className="grid gap-1">
              <CardTitle className="text-base">{j.title}</CardTitle>
              <CardDescription>
                {categoryName(j.category)} · {j.location ?? "—"} · Học vấn: {EDU_LABEL[j.edu_min]} · Kinh nghiệm: {months(j.exp_months)}
              </CardDescription>
            </div>
            {user?.role === "candidate" && <Button size="sm" onClick={() => setApplyJob(j)}>Ứng tuyển</Button>}
          </CardHeader>
          <CardContent className="grid gap-2 text-sm">
            <p className="line-clamp-3 text-muted-foreground">{j.requirements}</p>
            <div className="flex flex-wrap gap-1">{j.skills.slice(0, 12).map((s) => <Badge key={s} variant="secondary">{s}</Badge>)}</div>
          </CardContent>
        </Card>
      ))}
      <div className="flex items-center justify-center gap-2">
        <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Trước</Button>
        <span className="text-sm">{page}/{pages}</span>
        <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Sau</Button>
      </div>
      <ApplyDialog job={applyJob} onClose={() => setApplyJob(null)} />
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
            <Select value={cvId} onValueChange={(v) => setCvId(v ?? "")}>
              <SelectTrigger><SelectValue placeholder="Chọn CV" /></SelectTrigger>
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
  // Socket.IO báo khi phân tích xong; hỏi lại mỗi 3 giây khi còn CV đang xử lý (dự phòng mất kết nối socket)
  const cvs = useQuery({
    queryKey: ["cvs"], queryFn: api.myCVs,
    refetchInterval: (q) => (q.state.data?.some((c) => c.parse_status === "pending" || c.parse_status === "processing") ? 3000 : false),
  })
  const upload = useMutation({
    mutationFn: api.uploadCV,
    onSuccess: () => { toast("Đã tải lên, đang phân tích…"); qc.invalidateQueries({ queryKey: ["cvs"] }) },
    onError: (e) => toast.error(e.message),
  })
  // làm mới khi backend báo CV phân tích xong
  useEffect(() => {
    if (!socket) return
    const h = () => qc.invalidateQueries({ queryKey: ["cvs"] })
    socket.on("cv_parsed", h)
    return () => { socket.off("cv_parsed", h) }
  }, [socket, qc])
  return (
    <div className="grid gap-4">
      <Card>
        <CardHeader>
          <CardTitle>Tải CV lên</CardTitle>
          <CardDescription>PDF, Word (DOCX) hoặc ảnh scan (PNG/JPG), tối đa 10 MB. Thông tin cá nhân được ẩn danh trước khi phân tích.</CardDescription>
        </CardHeader>
        <CardContent className="flex gap-2">
          <Input ref={fileRef} type="file" accept=".pdf,.docx,.png,.jpg,.jpeg" className="max-w-sm" />
          <Button disabled={upload.isPending} onClick={() => {
            const f = fileRef.current?.files?.[0]
            if (f) upload.mutate(f)
          }}>{upload.isPending ? "Đang tải…" : "Tải lên"}</Button>
        </CardContent>
      </Card>
      {cvs.data?.map((cv) => (
        <Card key={cv.id}>
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle className="text-base">{cv.filename}</CardTitle>
            <Badge variant={cv.parse_status === "failed" ? "destructive" : cv.parse_status === "done" ? "default" : "secondary"}>
              {PARSE_LABEL[cv.parse_status]}
            </Badge>
          </CardHeader>
          <CardContent className="grid gap-2 text-sm">
            {cv.parse_error && <p className="text-destructive">{cv.parse_error}</p>}
            {cv.parsed && (
              <>
                <p><b>Chức danh:</b> {cv.parsed.title ?? "—"} · <b>Học vấn:</b> {EDU_LABEL[cv.parsed.education_level ?? ""] ?? "—"} · <b>Kinh nghiệm:</b> {months(cv.parsed.total_experience_months)}</p>
                <div className="flex flex-wrap items-center gap-1"><b className="mr-1">Kỹ năng:</b>{cv.parsed.technical_skills.map((s) => (
                  <Badge key={s} variant="secondary" title={quote(cv.parsed!, "technical_skills", s)}>{s}</Badge>
                ))}</div>
                <p className="text-xs text-muted-foreground">
                  Phân tích bằng {cv.parse_method === "llm" ? "AI (mỗi thông tin kèm câu trích dẫn từ CV — rê chuột lên kỹ năng để xem)" : "bộ quy tắc"}
                  {cv.parsed.dropped?.length ? ` · đã loại ${cv.parsed.dropped.length} thông tin không tìm thấy trong CV` : ""}
                </p>
                {cv.parsed.languages.length > 0 && <p><b>Ngoại ngữ:</b> {cv.parsed.languages.join(", ")}</p>}
              </>
            )}
            {cv.category_suggestions && (
              <p><b>Nhóm ngành phù hợp:</b> {cv.category_suggestions.map((c) => `${categoryName(c.category)} (${Math.round(c.score * 100)}%)`).join(" · ")}</p>
            )}
            {cv.parse_status === "done" && <Recommendations cvId={cv.id} />}
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

// Gợi ý việc làm cho một CV: truy hồi bằng vector (pgvector) rồi xếp hạng lại bằng điểm thuật toán
function Recommendations({ cvId }: { cvId: number }) {
  const [open, setOpen] = useState(false)
  const [applyJob, setApplyJob] = useState<Job | null>(null)
  const recs = useQuery({ queryKey: ["match", cvId], queryFn: () => api.matchJobs(cvId), enabled: open })
  if (!open) return <Button variant="outline" className="w-fit" onClick={() => setOpen(true)}>Gợi ý việc làm phù hợp</Button>
  return (
    <div className="grid gap-2">
      <Separator />
      <b>Việc làm phù hợp nhất</b>
      {recs.isLoading && <p className="text-muted-foreground">Đang tìm…</p>}
      {recs.error && <p className="text-destructive">{recs.error.message}</p>}
      {recs.data?.length === 0 && <p className="text-muted-foreground">Chưa có tin tuyển dụng phù hợp.</p>}
      {recs.data?.map(({ job, score, breakdown }) => (
        <div key={job.id} className="flex items-start justify-between gap-3 rounded-md border p-3">
          <div className="grid gap-1">
            <span className="font-medium">{job.title}</span>
            <span className="text-muted-foreground">{categoryName(job.category)} · {breakdown.reasons.join(" · ")}</span>
            {breakdown.missing_skills.length > 0 && (
              <span className="text-xs text-muted-foreground">Còn thiếu: {breakdown.missing_skills.slice(0, 6).join(", ")}</span>
            )}
          </div>
          <div className="grid justify-items-end gap-1">
            <Badge>{Math.round(score * 100)}%</Badge>
            <Button size="sm" onClick={() => setApplyJob(job)}>Ứng tuyển</Button>
          </div>
        </div>
      ))}
      <ApplyDialog job={applyJob} onClose={() => setApplyJob(null)} />
    </div>
  )
}

function quote(p: ParsedCV, field: string, value: string) {
  return p.evidence?.[field]?.find((e) => e.value === value)?.evidence
}

// ---------------- Đơn ứng tuyển ----------------
export function ApplicationsPage() {
  const apps = useQuery({ queryKey: ["applications"], queryFn: api.myApplications })
  const jobs = useQuery({
    queryKey: ["jobs-of-apps", apps.data?.map((a) => a.job_id)],
    queryFn: async () => Object.fromEntries(await Promise.all((apps.data ?? []).map(async (a) => [a.job_id, await api.job(a.job_id)]))),
    enabled: !!apps.data,
  })
  if (apps.data?.length === 0) return <p className="text-muted-foreground">Bạn chưa ứng tuyển vị trí nào.</p>
  return (
    <div className="grid gap-3">
      {apps.data?.map((a) => (
        <Card key={a.id}>
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle className="text-base">{jobs.data?.[a.job_id]?.title ?? `Tin #${a.job_id}`}</CardTitle>
            <Badge>{STATUS_LABEL[a.status]}</Badge>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            Mức phù hợp {Math.round((a.score ?? 0) * 100)}% · {a.score_breakdown?.reasons.join(" · ")}
          </CardContent>
        </Card>
      ))}
    </div>
  )
}
