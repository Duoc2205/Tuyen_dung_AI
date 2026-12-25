// Phòng phỏng vấn: các bước của người phỏng vấn trên MỘT buổi — Chuẩn bị -> Phỏng vấn -> Đánh giá -> Kết luận vòng.
// Bộ câu hỏi gợi ý sinh theo mẫu từ kết quả so khớp của thuật toán (kỹ năng khớp/thiếu, kinh nghiệm, học vấn) — không dùng LLM.
// Mọi quyết định (có mặt/vắng, phiếu, đạt/không đạt, bước tiếp theo) do người thực hiện; hệ thống không tự chuyển trạng thái hồ sơ.
import { useMutation, useQuery } from "@tanstack/react-query"
import {
  ArrowLeft, BellRing, BookOpenCheck, CalendarClock, CalendarPlus, Check, CircleCheck, CircleX, ClipboardCheck, Clock, DoorOpen,
  Download, ExternalLink, FileSignature, Flag, Lightbulb, LoaderCircle, MessageSquareText, NotebookPen, Pencil, Plus, ShieldAlert,
  Star, ThumbsDown, ThumbsUp, UserRound, UserX, Video,
} from "lucide-react"
import { useEffect, useMemo, useState } from "react"
import { Link, useParams } from "react-router-dom"
import { toast } from "sonner"

import { ConfirmButton, EmptyState, Loading, PageHeader, ScoreRing, StatusBadge } from "@/components/common"
import { ResponseBadge, Stars, Where, interviewState, usePipeline, useRefresh } from "@/components/pipeline"
import { Badge } from "@/components/ui/badge"
import { Button, buttonVariants } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Textarea } from "@/components/ui/textarea"
import { api, type ApplicantDetail, type Interview } from "@/lib/api"
import { CRITERIA, EDU_LABEL, MODE_LABEL, REC_LABEL, REC_STYLE, RESULT_LABEL, fmtDate, fmtDateTime, fmtTime, months, pct } from "@/lib/labels"
import { cn } from "@/lib/utils"

const STEPS = [
  { label: "Chuẩn bị", icon: BookOpenCheck },
  { label: "Phỏng vấn", icon: Video },
  { label: "Đánh giá", icon: Star },
  { label: "Kết luận vòng", icon: Flag },
] as const

// bước nên mở mặc định theo tình trạng buổi phỏng vấn
function currentStep(iv: Interview, now: number) {
  if (iv.status === "scheduled") return now < new Date(iv.at).getTime() - 30 * 60000 ? 0 : 1
  if (iv.status === "no_show") return 1
  if (iv.status === "done") return iv.scorecard ? 3 : 2
  return 0
}

function useNow(ms = 30000) {
  const [now, setNow] = useState(Date.now())
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), ms); return () => clearInterval(t) }, [ms])
  return now
}

function span(ms: number) {
  const m = Math.round(Math.abs(ms) / 60000)
  if (m < 60) return `${m} phút`
  const h = Math.floor(m / 60)
  if (h < 24) return `${h} giờ${m % 60 ? ` ${m % 60} phút` : ""}`
  const d = Math.floor(h / 24)
  return `${d} ngày${h % 24 ? ` ${h % 24} giờ` : ""}`
}

// ---------- bộ câu hỏi gợi ý ----------
type Question = { id: string; text: string }
type Group = { title: string; criterion: string; items: Question[] }

const MATCHED = [
  (s: string) => `Kể về một việc cụ thể bạn đã làm bằng ${s}: bài toán là gì, bạn phụ trách phần nào, kết quả ra sao?`,
  (s: string) => `Khi dùng ${s}, khó khăn lớn nhất bạn từng gặp là gì và bạn xử lý thế nào?`,
  (s: string) => `Nếu phải hướng dẫn người mới dùng ${s} trong một tuần, bạn sẽ bắt đầu từ đâu?`,
]
const MISSING = [
  (s: string) => `Bạn đã từng tiếp xúc với ${s} chưa? Nếu công việc cần dùng ngay, bạn sẽ học thế nào trong 2–4 tuần đầu?`,
  (s: string) => `Bạn đã dùng công cụ nào gần với ${s}? Điểm giống và khác là gì?`,
]

function buildKit(d: ApplicantDetail): Group[] {
  const b = d.application.score_breakdown
  const job = d.job
  const matched = b?.matched_skills ?? []
  const missing = b?.missing_skills ?? []
  const groups: Group[] = []
  if (matched.length) groups.push({
    title: `Kiểm chứng kỹ năng đã đáp ứng (${matched.length})`, criterion: "Chuyên môn",
    items: matched.slice(0, 4).map((s, i) => ({ id: `m-${s}`, text: MATCHED[i % MATCHED.length](s) })),
  })
  if (missing.length) groups.push({
    title: `Kỹ năng tin yêu cầu nhưng CV chưa thể hiện (${missing.length})`, criterion: "Giải quyết vấn đề",
    items: missing.slice(0, 4).map((s, i) => ({ id: `x-${s}`, text: MISSING[i % MISSING.length](s) })),
  })
  const exp: Question[] = []
  const have = b?.cv_experience_months ?? d.parsed?.total_experience_months ?? 0
  if (job.exp_months > 0 && have < job.exp_months)
    exp.push({ id: "exp-gap", text: `Tin cần khoảng ${months(job.exp_months)} kinh nghiệm, CV ghi nhận ${months(have)}. Dự án hay việc nào giúp bạn bù phần chênh lệch này?` })
  else
    exp.push({ id: "exp-fit", text: `Trong ${months(have)} kinh nghiệm, công việc nào gần nhất với vị trí “${job.title}”? Bạn đóng góp gì cụ thể?` })
  if ((b?.parts?.education ?? 1) < 1 && job.edu_min)
    exp.push({ id: "edu-gap", text: `Tin yêu cầu ${EDU_LABEL[job.edu_min] ?? job.edu_min}: bạn có khóa học, chứng chỉ hay kinh nghiệm nào bù đắp?` })
  exp.push({ id: "exp-learn", text: "Gần đây bạn tự học thêm điều gì cho công việc? Bạn áp dụng nó vào đâu?" })
  groups.push({ title: "Kinh nghiệm và học vấn", criterion: "Chuyên môn", items: exp })
  groups.push({
    title: "Giao tiếp, thái độ, mức độ phù hợp", criterion: "Giao tiếp · Thái độ",
    items: [
      { id: "fit-why", text: `Điều gì ở vị trí “${job.title}” khiến bạn quan tâm? Bạn muốn phát triển theo hướng nào trong 1–2 năm tới?` },
      { id: "fit-conflict", text: "Kể về một lần bạn bất đồng ý kiến với đồng nghiệp hoặc quản lý và cách bạn giải quyết." },
      { id: "fit-ask", text: "Bạn có câu hỏi nào về công việc, nhóm hay cách làm việc của chúng tôi?" },
    ],
  })
  return groups
}

function useChecklist(iid: number) {
  const key = `tdai_kit_${iid}`
  const [done, setDone] = useState<string[]>(() => { try { return JSON.parse(localStorage.getItem(key) ?? "[]") } catch { return [] } })
  const toggle = (id: string) => setDone((d) => {
    const next = d.includes(id) ? d.filter((x) => x !== id) : [...d, id]
    localStorage.setItem(key, JSON.stringify(next))
    return next
  })
  return { done, toggle }
}

function Kit({ groups, checklist, onNote, compact }: {
  groups: Group[]; checklist: ReturnType<typeof useChecklist>; onNote: (q: string) => void; compact?: boolean
}) {
  const total = groups.reduce((n, g) => n + g.items.length, 0)
  return (
    <Card>
      <CardHeader className="flex items-start justify-between gap-2">
        <div className="grid gap-1">
          <CardTitle className="flex items-center gap-2"><Lightbulb className="size-4 text-amber-500" />{compact ? "Câu hỏi trong buổi" : "Bộ câu hỏi gợi ý"}</CardTitle>
          <CardDescription>Sinh theo mẫu từ kết quả so khớp (kỹ năng khớp / thiếu, kinh nghiệm, học vấn) — không dùng AI tạo sinh. Đánh dấu câu đã hỏi.</CardDescription>
        </div>
        <span className="shrink-0 rounded-full bg-muted px-2 py-0.5 text-xs tabular-nums">{checklist.done.length}/{total} đã hỏi</span>
      </CardHeader>
      <CardContent className="grid gap-4">
        {groups.map((g) => (
          <section key={g.title} className="grid gap-1.5">
            <h3 className="flex flex-wrap items-center gap-2 text-sm font-semibold">{g.title}
              <span className="rounded bg-primary/10 px-1.5 text-[11px] font-medium text-primary">→ {g.criterion}</span></h3>
            {g.items.map((q) => {
              const on = checklist.done.includes(q.id)
              return (
                <div key={q.id} className={cn("group flex items-start gap-2.5 rounded-lg border p-2.5 text-sm transition-colors", on ? "border-emerald-200 bg-emerald-50/60" : "hover:bg-muted/40")}>
                  <button type="button" role="checkbox" aria-checked={on} aria-label="Đã hỏi" onClick={() => checklist.toggle(q.id)}
                    className={cn("mt-0.5 grid size-4.5 shrink-0 place-items-center rounded border", on ? "border-emerald-600 bg-emerald-600 text-white" : "border-muted-foreground/40 bg-background")}>
                    {on && <Check className="size-3" />}
                  </button>
                  <span className={cn("flex-1", on && "text-muted-foreground")}>{q.text}</span>
                  <button type="button" onClick={() => onNote(q.text)} title="Chép câu hỏi vào ghi chú"
                    className="shrink-0 rounded p-1 text-muted-foreground opacity-60 hover:bg-muted hover:text-primary group-hover:opacity-100"><NotebookPen className="size-3.5" /></button>
                </div>
              )
            })}
          </section>
        ))}
        <p className="flex items-start gap-1.5 rounded-md bg-amber-50 p-2 text-xs text-amber-900"><ShieldAlert className="mt-0.5 size-3.5 shrink-0" />
          Không hỏi về tuổi, giới tính, hôn nhân, thai sản, quê quán, dân tộc, tôn giáo… — không liên quan năng lực (BLLĐ 2019, Điều 3 khoản 8).</p>
      </CardContent>
    </Card>
  )
}

// ---------- ghi chú của người phỏng vấn ----------
function Notes({ iv, draft, setDraft }: { iv: Interview; draft: string; setDraft: (s: string) => void }) {
  const refresh = useRefresh()
  const [savedAt, setSavedAt] = useState<string | null>(null)
  const save = useMutation({
    mutationFn: () => api.saveInterviewNotes(iv.id, draft),
    onSuccess: () => { setSavedAt(new Date().toISOString()); refresh() },
    onError: (e) => toast.error(e.message),
  })
  const dirty = draft.trim() !== (iv.notes ?? "").trim()
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><NotebookPen className="size-4" />Ghi chú phỏng vấn</CardTitle>
        <CardDescription>Nội bộ — ứng viên không thấy. Tự lưu khi rời ô.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-2">
        <Textarea rows={10} className="min-h-48" value={draft} disabled={iv.status === "cancelled"} onChange={(e) => setDraft(e.target.value)}
          onBlur={() => dirty && save.mutate()} placeholder={"Điểm cần hỏi thêm, câu trả lời đáng chú ý, ví dụ ứng viên đưa ra…"} />
        <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
          <span>{save.isPending ? "Đang lưu…" : dirty ? "Chưa lưu" : savedAt ? `Đã lưu lúc ${fmtTime(savedAt)}` : iv.notes ? "Đã lưu" : ""}</span>
          <Button size="xs" variant="outline" disabled={!dirty || save.isPending} onClick={() => save.mutate()}>Lưu ghi chú</Button>
        </div>
      </CardContent>
    </Card>
  )
}

// ---------- trang ----------
export function InterviewRoomPage() {
  const id = Number(useParams().id), iid = Number(useParams().iid)
  const d = useQuery({ queryKey: ["applicant", id], queryFn: () => api.applicantDetail(id) })
  const tl = useQuery({ queryKey: ["timeline", id], queryFn: () => api.timeline(id) })
  const iv = tl.data?.interviews.find((x) => x.id === iid)
  if (d.isLoading || tl.isLoading) return <Loading />
  if (!d.data || !iv) return <EmptyState icon={DoorOpen} title="Không tìm thấy buổi phỏng vấn"
    action={<Link to={`/recruiter/applications/${id}`} className={buttonVariants({ variant: "outline" })}>Về hồ sơ</Link>} />
  return <Room key={iv.id} d={d.data} iv={iv} rounds={tl.data!.interviews} />
}

function Room({ d, iv, rounds }: { d: ApplicantDetail; iv: Interview; rounds: Interview[] }) {
  const a = d.application
  const now = useNow()
  const pa = usePipeline()
  const refresh = useRefresh()
  const auto = currentStep(iv, now)
  const [step, setStep] = useState<number | null>(null)
  const cur = step ?? auto
  const kit = useMemo(() => buildKit(d), [d])
  const checklist = useChecklist(iv.id)
  const [draft, setDraft] = useState(iv.notes ?? "")
  const addNote = (q: string) => { setDraft((t) => `${t ? t.replace(/\s*$/, "\n") : ""}• ${q}\n  → `); toast.success("Đã chép câu hỏi vào ghi chú") }
  const who = d.contact?.full_name ?? `Ứng viên ẩn danh #${a.id}`
  const start = new Date(iv.at).getTime(), end = start + iv.duration_min * 60000
  const st = interviewState(iv)
  const ok = (msg: string) => () => { toast.success(msg); refresh() }
  const fail = (e: Error) => toast.error(e.message)
  const remind = useMutation({ mutationFn: () => api.remindInterview(iv.id), onSuccess: ok("Đã nhắc ứng viên · thông báo gửi ngay"), onError: fail })
  const attend = useMutation({
    mutationFn: (v: boolean) => api.markAttendance(iv.id, v),
    onSuccess: (_, v) => { ok(v ? "Đã ghi nhận buổi phỏng vấn · chuyển sang chấm phiếu" : "Đã ghi nhận ứng viên vắng mặt · ứng viên được báo")(); setStep(null) },
    onError: fail,
  })
  const result = useMutation({ mutationFn: (r: "pass" | "fail") => api.roundResult(iv.id, r), onSuccess: ok("Đã lưu kết luận vòng"), onError: fail })
  const cancel = useMutation({ mutationFn: () => api.cancelRound(iv.id), onSuccess: ok("Đã hủy buổi phỏng vấn · ứng viên được báo"), onError: fail })
  const recent = iv.reminded_at && new Date(iv.reminded_at).getTime() > now - 3600000
  const live = iv.status === "scheduled" && now >= start && now < end
  const inInterview = a.status === "interview"
  const later = rounds.find((r) => r.round > iv.round && r.status !== "cancelled")  // vòng sau đã hẹn

  const doneOf = (i: number) => [iv.status !== "scheduled" || now >= start, iv.status !== "scheduled", !!iv.scorecard || iv.status === "no_show", !!iv.result || iv.status === "no_show"][i]

  return (
    <>
      <Link to={`/recruiter/applications/${a.id}`} className="flex w-fit items-center gap-1.5 text-sm text-muted-foreground hover:text-primary">
        <ArrowLeft className="size-4" />Hồ sơ {who}</Link>
      <PageHeader icon={DoorOpen} title={`Phòng phỏng vấn · vòng ${iv.round}`}
        description={<>{who} · {a.job_title} · {fmtDateTime(iv.at)} ({iv.duration_min} phút) · {MODE_LABEL[iv.mode]}</>}
        actions={<span className={cn("rounded-full px-2.5 py-1 text-xs font-medium", st.cls)}>{live ? "Đang diễn ra" : st.label}</span>} />

      {iv.status === "cancelled" && <p className="rounded-lg border bg-muted/50 p-3 text-sm text-muted-foreground">Buổi phỏng vấn này đã hủy.</p>}

      {/* các bước của người phỏng vấn */}
      <ol className="grid grid-cols-2 gap-2 md:grid-cols-4" aria-label="Các bước phỏng vấn">
        {STEPS.map((s, i) => {
          const done = doneOf(i) && i !== cur
          return (
            <li key={s.label}>
              <button type="button" onClick={() => setStep(i)} aria-current={i === cur ? "step" : undefined}
                className={cn("flex w-full items-center gap-2.5 rounded-xl border p-3 text-left transition-colors",
                  i === cur ? "border-primary bg-primary/5 ring-2 ring-primary/15" : "bg-background hover:border-primary/40")}>
                <span className={cn("grid size-8 shrink-0 place-items-center rounded-lg",
                  i === cur ? "bg-primary text-primary-foreground" : done ? "bg-emerald-100 text-emerald-700" : "bg-muted text-muted-foreground")}>
                  {done ? <Check className="size-4" /> : <s.icon className="size-4" />}
                </span>
                <span className="grid">
                  <span className="text-[11px] text-muted-foreground">Bước {i + 1}{i === auto && i !== cur ? " · nên làm" : ""}</span>
                  <span className="text-sm font-medium">{s.label}</span>
                </span>
              </button>
            </li>
          )
        })}
      </ol>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="grid content-start gap-4 lg:col-span-2">
          {cur === 0 && (
            <>
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2"><CalendarClock className="size-4" />Thông tin buổi phỏng vấn</CardTitle>
                  <CardDescription>{iv.status === "scheduled" && now < start ? `Bắt đầu sau ${span(start - now)}` : `Hẹn lúc ${fmtDateTime(iv.at)}`}</CardDescription>
                </CardHeader>
                <CardContent className="grid gap-3 text-sm">
                  <div className="grid gap-2 sm:grid-cols-2">
                    <span className="flex items-center gap-1.5"><Clock className="size-3.5" />{fmtTime(iv.at)}–{fmtTime(new Date(end).toISOString())}, {fmtDate(iv.at)}</span>
                    <Where iv={iv} />
                    <span className="flex items-center gap-1.5"><UserRound className="size-3.5" />{iv.interviewer ?? "Chưa ghi người phỏng vấn"}</span>
                    <span className="flex items-center gap-2">Ứng viên: <ResponseBadge r={iv.candidate_response} /></span>
                  </div>
                  {iv.response_note && <p className="rounded-md bg-amber-50 p-2 text-amber-900">Ứng viên nhắn: “{iv.response_note}”</p>}
                  {iv.message && <p className="flex gap-1.5 rounded-md bg-muted/60 p-2 text-muted-foreground"><MessageSquareText className="mt-0.5 size-3.5 shrink-0" />{iv.message}</p>}
                  {iv.status === "scheduled" && now < start && (
                    <div className="flex flex-wrap gap-2 border-t pt-3">
                      <Button size="sm" variant="outline" disabled={!!recent || remind.isPending} onClick={() => remind.mutate()}
                        title={recent ? "Mỗi giờ nhắc tối đa 1 lần" : undefined}>
                        <BellRing />{recent ? `Đã nhắc lúc ${fmtTime(iv.reminded_at!)}` : "Nhắc ứng viên"}</Button>
                      <Button size="sm" variant="outline" onClick={() => pa.act(a, "reschedule", iv)}><Pencil />Đổi lịch</Button>
                      <Button size="sm" variant="ghost" onClick={() => api.downloadIcs(iv.id).catch(fail)}><Download />Thêm vào lịch (.ics)</Button>
                      <ConfirmButton title="Hủy buổi phỏng vấn?" confirmLabel="Hủy buổi" busy={cancel.isPending}
                        description="Ứng viên được báo ngay. Hồ sơ vẫn ở bước Phỏng vấn — bạn có thể hẹn lại sau."
                        onConfirm={() => cancel.mutate()}
                        trigger={<Button size="sm" variant="ghost" className="text-rose-700 hover:bg-rose-50"><CircleX />Hủy buổi</Button>} />
                    </div>
                  )}
                </CardContent>
              </Card>
              <Kit groups={kit} checklist={checklist} onNote={addNote} />
            </>
          )}

          {cur === 1 && (
            <>
              <Card className={cn(live && "border-emerald-300", iv.status === "no_show" && "border-rose-200")}>
                <CardContent className="grid gap-3">
                  {iv.status === "no_show" ? (
                    <>
                      <p className="flex items-center gap-2 font-medium text-rose-700"><UserX className="size-5" />Ứng viên vắng mặt buổi này — ứng viên đã được báo.</p>
                      <p className="text-sm text-muted-foreground">Bạn quyết định hẹn lại hay kết thúc hồ sơ; hệ thống không tự từ chối.</p>
                      {inInterview && !later && (
                        <div className="flex flex-wrap gap-2">
                          <Button size="sm" onClick={() => pa.act(a, "schedule")}><CalendarPlus />Hẹn lại (vòng mới)</Button>
                          <Button size="sm" variant="outline" className="text-rose-700" onClick={() => pa.act(a, "reject", undefined, "no_show")}><CircleX />Từ chối · vắng mặt</Button>
                        </div>
                      )}
                    </>
                  ) : iv.status === "done" ? (
                    <p className="flex items-center gap-2 font-medium text-emerald-700"><CircleCheck className="size-5" />Đã phỏng vấn — chuyển sang chấm phiếu đánh giá.</p>
                  ) : (
                    <>
                      <div className="flex flex-wrap items-center gap-3">
                        <span className={cn("grid size-10 place-items-center rounded-xl", live ? "bg-emerald-100 text-emerald-700" : "bg-violet-100 text-violet-700")}>
                          {live ? <span className="relative flex size-3"><span className="absolute inline-flex size-full animate-ping rounded-full bg-emerald-400 opacity-75" /><span className="relative inline-flex size-3 rounded-full bg-emerald-500" /></span> : <Clock className="size-5" />}
                        </span>
                        <div className="grid">
                          <span className="font-semibold">{now < start ? `Bắt đầu lúc ${fmtTime(iv.at)} — còn ${span(start - now)}` : live ? `Đang diễn ra · dự kiến kết thúc ${fmtTime(new Date(end).toISOString())}` : "Đã qua giờ hẹn"}</span>
                          <span className="text-sm text-muted-foreground">{now < start ? "Có thể ghi chú và xem câu hỏi trước." : "Xác nhận buổi phỏng vấn đã diễn ra, hoặc ghi nhận ứng viên vắng mặt."}</span>
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {iv.mode === "online" && /^https?:\/\//.test(iv.location) && (
                          <a href={iv.location} target="_blank" rel="noreferrer" className={buttonVariants({ size: "sm", variant: live ? "default" : "outline" })}><ExternalLink />Vào phòng họp</a>)}
                        <Button size="sm" disabled={now < start || attend.isPending} onClick={() => attend.mutate(true)}><ClipboardCheck />Đã phỏng vấn xong</Button>
                        <ConfirmButton title="Ghi nhận ứng viên vắng mặt?" confirmLabel="Ứng viên vắng mặt" busy={attend.isPending}
                          description="Ứng viên nhận thông báo vắng mặt. Sau đó bạn có thể hẹn lại vòng mới hoặc từ chối (lý do: vắng mặt)."
                          onConfirm={() => attend.mutate(false)}
                          trigger={<Button size="sm" variant="outline" disabled={now < start} className="text-rose-700"><UserX />Ứng viên vắng mặt</Button>} />
                      </div>
                    </>
                  )}
                </CardContent>
              </Card>
              {iv.status !== "no_show" && <Kit groups={kit} checklist={checklist} onNote={addNote} compact />}
            </>
          )}

          {cur === 2 && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2"><Star className="size-4" />Phiếu đánh giá vòng {iv.round}</CardTitle>
                <CardDescription>Đánh giá của người phỏng vấn (1–5 theo 4 tiêu chí) — tách biệt với điểm phù hợp {pct(a.score)} do thuật toán tính; ứng viên không thấy.</CardDescription>
              </CardHeader>
              <CardContent className="grid gap-3">
                {iv.status === "no_show" ? <p className="text-sm text-muted-foreground">Ứng viên vắng mặt — không chấm phiếu.</p>
                  : now < start ? <p className="text-sm text-muted-foreground">Chấm phiếu sau khi phỏng vấn (từ {fmtDateTime(iv.at)}).</p>
                  : iv.scorecard ? (
                    <>
                      <div className="flex flex-wrap items-center gap-2">
                        <Stars value={iv.scorecard.avg} className="text-sm" />
                        <span className={cn("rounded-full px-2 py-0.5 text-xs font-medium", REC_STYLE[iv.scorecard.recommendation])}>{REC_LABEL[iv.scorecard.recommendation]}</span>
                        <span className="text-xs text-muted-foreground">{iv.scorecard.by}{iv.scorecard.at ? ` · ${fmtDate(iv.scorecard.at)}` : ""}</span>
                      </div>
                      <div className="grid gap-2 sm:grid-cols-2">
                        {CRITERIA.map((c) => {
                          const v = iv.scorecard!.ratings[c.key] ?? 0
                          return (
                            <div key={c.key} className="grid gap-1">
                              <span className="flex justify-between text-sm"><span>{c.label}</span><b className="tabular-nums">{v}/5</b></span>
                              <span className="h-1.5 rounded-full bg-muted"><span className="block h-full rounded-full bg-amber-400" style={{ width: `${v * 20}%` }} /></span>
                            </div>
                          )
                        })}
                      </div>
                      {iv.scorecard.comment && <p className="rounded-md bg-muted/60 p-2 text-sm">“{iv.scorecard.comment}”</p>}
                      <div className="flex gap-2">
                        <Button size="sm" variant="outline" onClick={() => pa.score(iv)}><Pencil />Sửa phiếu</Button>
                        {!iv.result && <Button size="sm" onClick={() => setStep(3)}><Flag />Sang kết luận vòng</Button>}
                      </div>
                    </>
                  ) : (
                    <div className="flex flex-wrap items-center gap-3 rounded-lg border border-dashed p-4">
                      <span className="flex-1 text-sm text-muted-foreground">Đã hỏi {checklist.done.length} câu gợi ý. Chấm ngay khi còn nhớ rõ — dùng ghi chú bên phải để đối chiếu.</span>
                      <Button onClick={() => pa.score(iv)}><Star />Chấm phiếu đánh giá</Button>
                    </div>
                  )}
              </CardContent>
            </Card>
          )}

          {cur === 3 && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2"><Flag className="size-4" />Kết luận vòng {iv.round}</CardTitle>
                <CardDescription>Quyết định của bạn — hệ thống không tự chuyển trạng thái hồ sơ; bước tiếp theo bạn tự chọn bên dưới.</CardDescription>
              </CardHeader>
              <CardContent className="grid gap-4">
                {iv.status !== "done" ? (
                  <p className="text-sm text-muted-foreground">{iv.status === "no_show" ? "Ứng viên vắng mặt — xem bước Phỏng vấn để hẹn lại hoặc từ chối." : "Kết luận sau khi phỏng vấn xong."}</p>
                ) : (
                  <>
                    <div className="grid gap-2 rounded-lg bg-muted/50 p-3 text-sm sm:grid-cols-3">
                      <span>Điểm phù hợp (thuật toán): <b>{pct(a.score)}</b></span>
                      <span className="flex items-center gap-1.5">Phiếu: {iv.scorecard ? <Stars value={iv.scorecard.avg} /> : <i className="text-muted-foreground">chưa chấm</i>}</span>
                      <span>Đề xuất: {iv.scorecard ? <b>{REC_LABEL[iv.scorecard.recommendation]}</b> : "—"}</span>
                    </div>
                    <div className="grid gap-2 sm:grid-cols-2">
                      {(["pass", "fail"] as const).map((r) => (
                        <button key={r} type="button" disabled={result.isPending} onClick={() => result.mutate(r)} aria-pressed={iv.result === r}
                          className={cn("flex items-center gap-3 rounded-xl border-2 p-4 text-left transition-colors",
                            iv.result === r ? (r === "pass" ? "border-emerald-500 bg-emerald-50" : "border-rose-500 bg-rose-50") : "hover:border-primary/40")}>
                          {r === "pass" ? <ThumbsUp className="size-5 text-emerald-600" /> : <ThumbsDown className="size-5 text-rose-600" />}
                          <span className="grid"><span className="font-semibold">{RESULT_LABEL[r]}</span>
                            <span className="text-xs text-muted-foreground">{r === "pass" ? "Hẹn vòng tiếp hoặc gửi lời mời nhận việc" : "Từ chối kèm thư cho ứng viên"}</span></span>
                          {result.isPending && result.variables === r && <LoaderCircle className="ml-auto size-4 animate-spin" />}
                        </button>
                      ))}
                    </div>
                    {iv.result && (
                      <div className="grid gap-2 border-t pt-4">
                        <span className="text-sm font-medium">Bước tiếp theo</span>
                        {later ? (
                          <Link to={`/recruiter/applications/${a.id}/interviews/${later.id}`} className="flex w-fit items-center gap-2 rounded-lg border p-2.5 text-sm hover:bg-muted/40">
                            <DoorOpen className="size-4 text-primary" />Đã hẹn vòng {later.round} · {fmtDateTime(later.at)}<span className="font-medium text-primary">Mở phòng phỏng vấn →</span></Link>
                        ) : !inInterview ? <span className="flex items-center gap-2 text-sm">Hồ sơ hiện ở bước <StatusBadge status={a.status} /></span>
                          : iv.result === "pass" ? (
                            <div className="flex flex-wrap gap-2">
                              <Button onClick={() => pa.act(a, "schedule")}><Plus />Hẹn vòng {iv.round + 1}</Button>
                              <Button variant="outline" onClick={() => pa.act(a, "offer")}><FileSignature />Gửi lời mời nhận việc</Button>
                            </div>
                          ) : <div><Button variant="outline" className="text-rose-700" onClick={() => pa.act(a, "reject", undefined, "interview")}><CircleX />Từ chối kèm thư</Button></div>}
                      </div>
                    )}
                  </>
                )}
              </CardContent>
            </Card>
          )}
        </div>

        {/* cột phải: ứng viên + ghi chú + các vòng */}
        <div className="grid content-start gap-4">
          <Card>
            <CardContent className="grid gap-3">
              <div className="flex items-center gap-3">
                <ScoreRing value={a.score} size={52} stroke={5} />
                <div className="grid min-w-0">
                  <span className="truncate font-semibold">{who}</span>
                  <span className="text-xs text-muted-foreground">Xếp hạng #{d.rank}/{d.total_applicants} · {d.parsed?.title ?? "—"}</span>
                </div>
              </div>
              <div className="grid gap-1 text-xs text-muted-foreground">
                <span>Kinh nghiệm: <b className="text-foreground">{months(a.score_breakdown?.cv_experience_months ?? d.parsed?.total_experience_months ?? 0)}</b> (tin cần {months(d.job.exp_months)})</span>
                <span>Học vấn: <b className="text-foreground">{EDU_LABEL[d.parsed?.education_level ?? ""] ?? "—"}</b></span>
              </div>
              <div className="flex flex-wrap gap-1">
                {a.score_breakdown?.matched_skills.map((s) => <Badge key={s} className="bg-emerald-50 text-emerald-700">{s}</Badge>)}
                {a.score_breakdown?.missing_skills.map((s) => <Badge key={s} variant="outline" className="text-amber-700">thiếu {s}</Badge>)}
              </div>
              <Link to={`/recruiter/applications/${a.id}`} className="text-xs font-medium text-primary hover:underline">Xem CV (đã ẩn danh) và giải thích điểm →</Link>
            </CardContent>
          </Card>
          <Notes iv={iv} draft={draft} setDraft={setDraft} />
          {rounds.length > 1 && (
            <Card>
              <CardHeader><CardTitle className="text-sm">Các vòng của hồ sơ</CardTitle></CardHeader>
              <CardContent className="grid gap-1.5">
                {rounds.map((r) => {
                  const s = interviewState(r)
                  return (
                    <Link key={r.id} to={`/recruiter/applications/${a.id}/interviews/${r.id}`}
                      className={cn("flex items-center justify-between gap-2 rounded-lg border p-2 text-sm hover:bg-muted/40", r.id === iv.id && "border-primary bg-primary/5")}>
                      <span>Vòng {r.round} · {fmtDate(r.at)}</span>
                      <span className="flex items-center gap-1.5">{r.scorecard && <Stars value={r.scorecard.avg} />}<span className={cn("rounded-full px-2 py-0.5 text-[11px] font-medium", s.cls)}>{s.label}</span></span>
                    </Link>
                  )
                })}
              </CardContent>
            </Card>
          )}
        </div>
      </div>
      {pa.dialogs}
    </>
  )
}
