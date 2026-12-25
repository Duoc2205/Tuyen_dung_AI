// Quy trình tuyển dụng có hướng dẫn (phía nhà tuyển dụng): mỗi bước chỉ hiện thao tác hợp lệ, mỗi thao tác có hộp thoại riêng
// (hẹn phỏng vấn, gửi lời mời nhận việc, từ chối kèm thư, phiếu đánh giá). Người quyết định — hệ thống kiểm tra, ghi nhật ký, báo ứng viên.
import { useMutation, useQueryClient } from "@tanstack/react-query"
import {
  Ban, Building2, CalendarClock, CalendarPlus, Check, CircleCheck, CircleX, Clock, DoorOpen, Download, Eye, FileSignature, History,
  LoaderCircle, MapPin, MessageSquareText, MoreHorizontal, Pencil, Phone, RotateCcw, Send, Star, TriangleAlert, UserCheck, Video,
} from "lucide-react"
import { useState, type FormEvent, type ReactNode } from "react"
import { Link } from "react-router-dom"
import { toast } from "sonner"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import {
  ApiError, api, type AppStatus, type Interview, type InterviewMode, type RecruiterApplication, type Recommendation, type RejectReason,
  type Scorecard, type TimelineEvent,
} from "@/lib/api"
import {
  CRITERIA, FLOW, MODE_LABEL, REC_LABEL, REC_STYLE, REJECT_LABEL, STATUS_LABEL, eventText, fmtDate, fmtDateTime, fmtTime,
} from "@/lib/labels"
import { cn } from "@/lib/utils"

type Kind = "review" | "schedule" | "reschedule" | "offer" | "reject" | "reopen" | "hire" | "scorecard"
type Dlg =
  | { kind: "schedule"; app: RecruiterApplication; interview?: Interview }
  | { kind: "offer"; app: RecruiterApplication }
  | { kind: "reject"; ids: number[]; jobTitle: string; withdraw?: boolean; reason?: RejectReason }
  | { kind: "scorecard"; interview: Interview }
  | { kind: "hire"; app: RecruiterApplication }
  | null

export const MODE_ICON = { onsite: Building2, online: Video, phone: Phone }
const isUrl = (s: string) => /^https?:\/\//.test(s)
const upcoming = (iso: string | null | undefined) => !!iso && new Date(iso).getTime() > Date.now()

export function useRefresh() {
  const qc = useQueryClient()
  return () => {
    for (const k of ["applicants", "applicant", "recruiter-summary", "timeline", "calendar"]) qc.invalidateQueries({ queryKey: [k] })
  }
}

// ---------- hook dùng chung: danh sách, Kanban, trang chi tiết, lịch phỏng vấn ----------
export function usePipeline() {
  const [dlg, setDlg] = useState<Dlg>(null)
  const refresh = useRefresh()
  const move = useMutation({
    mutationFn: ({ id, status }: { id: number; status: AppStatus }) => api.updateApplication(id, { status }),
    onSuccess: (a) => { toast.success(`Đã chuyển sang “${STATUS_LABEL[a.status]}” · ứng viên được báo ngay`); refresh() },
    onError: (e) => toast.error(e.message),
  })
  const act = (a: RecruiterApplication, kind: Kind, interview?: Interview, reason?: RejectReason) => {
    if (kind === "review" || kind === "reopen") return move.mutate({ id: a.id, status: "reviewing" })
    if (kind === "schedule" || kind === "reschedule") return setDlg({ kind: "schedule", app: a, interview })
    if (kind === "offer") return setDlg({ kind: "offer", app: a })
    if (kind === "reject") return setDlg({ kind: "reject", ids: [a.id], jobTitle: a.job_title ?? "", withdraw: a.status === "offered", reason })
    if (kind === "hire") return setDlg({ kind: "hire", app: a })
    if (kind === "scorecard" && interview) return setDlg({ kind: "scorecard", interview })
  }
  // kéo thả trên Kanban: kiểm tra bước hợp lệ rồi mở đúng hộp thoại
  const dropTo = (a: RecruiterApplication, to: AppStatus) => {
    if (to === a.status) return
    if (!FLOW[a.status].includes(to)) {
      toast.error(`Không thể chuyển từ “${STATUS_LABEL[a.status]}” sang “${STATUS_LABEL[to]}”`)
      return
    }
    const kind: Kind = { reviewing: a.status === "rejected" ? "reopen" : "review", interview: "schedule", offered: "offer",
      rejected: "reject", hired: "hire", submitted: "review" }[to] as Kind
    act(a, kind)
  }
  const bulkReject = (ids: number[], jobTitle: string) => setDlg({ kind: "reject", ids, jobTitle })
  const score = (interview: Interview) => setDlg({ kind: "scorecard", interview })
  const close = () => setDlg(null)
  const dialogs = (
    <>
      {dlg?.kind === "schedule" && <ScheduleDialog app={dlg.app} interview={dlg.interview} onClose={close} />}
      {dlg?.kind === "offer" && <OfferDialog app={dlg.app} onClose={close} />}
      {dlg?.kind === "reject" && <RejectDialog ids={dlg.ids} jobTitle={dlg.jobTitle} withdraw={dlg.withdraw} initial={dlg.reason} onClose={close} />}
      {dlg?.kind === "scorecard" && <ScorecardDialog interview={dlg.interview} onClose={close} />}
      {dlg?.kind === "hire" && (
        <SimpleConfirm title="Xác nhận ứng viên đã nhận việc?" busy={move.isPending} confirmLabel="Xác nhận đã nhận việc"
          description="Dùng khi ứng viên đã nhận lời qua điện thoại hoặc email. Hồ sơ chuyển sang “Đã tuyển” và được ghi vào nhật ký."
          onClose={close} onConfirm={() => move.mutate({ id: dlg.app.id, status: "hired" }, { onSuccess: close })} />
      )}
    </>
  )
  return { act, dropTo, bulkReject, score, dialogs, busy: move.isPending }
}

// ---------- thao tác theo bước ----------
type Action = { kind: Kind | "detail"; label: string; icon: typeof Check; tone?: "danger"; disabled?: string }

export function actionsFor(a: RecruiterApplication): { primary?: Action; more: Action[] } {
  const reject: Action = { kind: "reject", label: "Từ chối", icon: CircleX, tone: "danger" }
  const soon = upcoming(a.interview_at)
  switch (a.status) {
    case "submitted":
      return { primary: { kind: "review", label: "Xem xét", icon: Eye },
        more: [{ kind: "schedule", label: "Mời phỏng vấn", icon: CalendarPlus }, reject] }
    case "reviewing":
      return { primary: { kind: "schedule", label: "Mời phỏng vấn", icon: CalendarPlus },
        more: [{ kind: "offer", label: "Gửi lời mời nhận việc", icon: FileSignature }, reject] }
    case "interview":
      return {
        primary: soon ? { kind: "detail", label: "Lịch & đánh giá", icon: CalendarClock } : { kind: "offer", label: "Gửi lời mời nhận việc", icon: FileSignature },
        more: [{ kind: "schedule", label: "Hẹn vòng tiếp theo", icon: CalendarPlus, disabled: soon ? "Vòng hiện tại chưa diễn ra" : undefined },
          ...(soon ? [{ kind: "offer", label: "Gửi lời mời nhận việc", icon: FileSignature, disabled: "Chờ phỏng vấn xong" } as Action] : []), reject],
      }
    case "offered":
      return { primary: { kind: "hire", label: "Xác nhận đã nhận việc", icon: UserCheck },
        more: [{ kind: "offer", label: "Sửa / gia hạn lời mời", icon: Pencil }, { ...reject, label: "Rút lời mời" }] }
    case "rejected":
      return { primary: { kind: "reopen", label: "Mở lại hồ sơ", icon: RotateCcw }, more: [] }
    default:
      return { more: [] }
  }
}

export function NextActions({ app, onAct, compact, busy }: {
  app: RecruiterApplication; onAct: (kind: Kind) => void; compact?: boolean; busy?: boolean
}) {
  const { primary, more } = actionsFor(app)
  if (!primary && !more.length)
    return <Badge className="bg-emerald-50 text-emerald-700"><CircleCheck />Đã tuyển</Badge>
  const btn = (x: Action, variant: "default" | "outline") => x.kind === "detail"
    ? <Link key={x.label} to={`/recruiter/applications/${app.id}`}
      className="inline-flex h-8 items-center gap-1.5 rounded-lg border bg-background px-2.5 text-sm font-medium hover:bg-muted"><x.icon className="size-4" />{x.label}</Link>
    : <Button key={x.label} size="sm" variant={variant} disabled={busy || !!x.disabled} title={x.disabled}
      className={cn(x.tone === "danger" && "text-rose-700 hover:bg-rose-50 hover:text-rose-800")} onClick={() => onAct(x.kind as Kind)}>
      <x.icon />{x.label}</Button>
  if (!compact) {  // trang chi tiết: bỏ nút "Lịch & đánh giá" (đang ở chính trang đó)
    const p = primary?.kind === "detail" ? undefined : primary
    return <div className="flex flex-wrap gap-2">{p && btn(p, app.status === "rejected" ? "outline" : "default")}{more.map((x) => btn(x, "outline"))}</div>
  }
  return (
    <div className="flex items-center gap-1">
      {primary && btn(primary, app.status === "rejected" ? "outline" : "default")}
      {more.length > 0 && (
        <DropdownMenu>
          <DropdownMenuTrigger className="grid size-8 place-items-center rounded-lg border bg-background hover:bg-muted" aria-label="Thao tác khác">
            <MoreHorizontal className="size-4" />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-56">
            {more.map((x) => (
              <DropdownMenuItem key={x.label} disabled={!!x.disabled} variant={x.tone === "danger" ? "destructive" : undefined}
                onClick={() => onAct(x.kind as Kind)}>
                <x.icon />{x.label}{x.disabled && <span className="ml-auto text-[10px] text-muted-foreground">{x.disabled}</span>}
              </DropdownMenuItem>
            ))}
          </DropdownMenuContent>
        </DropdownMenu>
      )}
    </div>
  )
}

// ---------- hộp thoại ----------
const toLocalInput = (d: Date) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
const isoDate = (d: Date) => toLocalInput(d).slice(0, 10)
const addDays = (n: number) => new Date(Date.now() + n * 86400000)
const keep = (d: string | null | undefined) => (d && d >= isoDate(new Date()) ? d : null)  // giữ ngày cũ nếu chưa qua (sửa lời mời), quá hạn thì đề xuất ngày mới
function nextSlot() {  // 9:00 ngày làm việc kế tiếp
  const d = addDays(1)
  while (d.getDay() === 0 || d.getDay() === 6) d.setDate(d.getDate() + 1)
  d.setHours(9, 0, 0, 0)
  return d
}

function ScheduleDialog({ app, interview, onClose }: { app: RecruiterApplication; interview?: Interview; onClose: () => void }) {
  const refresh = useRefresh()
  const round = interview?.round ?? app.rounds + 1
  const job = app.job_title ?? "vị trí"
  const [mode, setMode] = useState<InterviewMode>(interview?.mode ?? "onsite")
  const [conflict, setConflict] = useState<string | null>(null)
  const [last, setLast] = useState<Parameters<typeof api.addInterview>[1] | null>(null)
  const save = useMutation({
    mutationFn: (b: Parameters<typeof api.addInterview>[1]) => interview ? api.updateInterview(interview.id, b) : api.addInterview(app.id, b),
    onSuccess: () => { toast.success(interview ? "Đã đổi lịch · ứng viên được báo và xác nhận lại" : `Đã gửi lịch phỏng vấn vòng ${round} cho ứng viên`); refresh(); onClose() },
    onError: (e) => {
      if (e instanceof ApiError && e.status === 409 && e.message.startsWith("Trùng lịch")) setConflict(e.message)
      else toast.error(e.message)
    },
  })
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
    const b = { at: new Date(f.at).toISOString(), duration_min: Number(f.duration), mode, location: f.location,
      interviewer: f.interviewer || null, message: f.message || null }
    setLast(b); setConflict(null); save.mutate(b)
  }
  const locLabel = { onsite: "Địa chỉ", online: "Link họp trực tuyến", phone: "Số điện thoại / ghi chú cuộc gọi" }[mode]
  const locHint = { onsite: "VD: Phòng họp tầng 5, 1 Duy Tân, Cầu Giấy", online: "https://meet.google.com/…", phone: "Nhà tuyển dụng sẽ gọi số ứng viên đã cung cấp" }[mode]
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{interview ? `Đổi lịch phỏng vấn vòng ${round}` : `Hẹn phỏng vấn vòng ${round}`}</DialogTitle>
          <DialogDescription>{job} · ứng viên nhận thông báo ngay, xác nhận tham gia hoặc xin đổi lịch trên hệ thống</DialogDescription>
        </DialogHeader>
        <form className="grid gap-4" onSubmit={submit}>
          <div className="grid gap-2">
            <Label>Hình thức</Label>
            <div className="grid grid-cols-3 gap-2">
              {(["onsite", "online", "phone"] as const).map((m) => {
                const Icon = MODE_ICON[m]
                return (
                  <button key={m} type="button" onClick={() => setMode(m)}
                    className={cn("flex items-center justify-center gap-2 rounded-lg border px-3 py-2 text-sm transition-colors",
                      mode === m ? "border-primary bg-primary/5 font-medium text-primary ring-1 ring-primary" : "hover:bg-muted")}>
                    <Icon className="size-4" />{MODE_LABEL[m]}
                  </button>
                )
              })}
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-[1fr_140px]">
            <div className="grid gap-2">
              <Label htmlFor="iv_at">Thời gian</Label>
              <Input id="iv_at" name="at" type="datetime-local" required min={toLocalInput(new Date())}
                defaultValue={toLocalInput(interview ? new Date(interview.at) : nextSlot())} />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="iv_dur">Thời lượng</Label>
              <select id="iv_dur" name="duration" defaultValue={String(interview?.duration_min ?? 60)}
                className="h-9 rounded-lg border bg-background px-2 text-sm">
                {[30, 45, 60, 90, 120].map((m) => <option key={m} value={m}>{m} phút</option>)}
              </select>
            </div>
          </div>
          <div className="grid gap-2">
            <Label htmlFor="iv_loc">{locLabel}</Label>
            <Input id="iv_loc" name="location" required maxLength={500} placeholder={locHint} key={mode}
              defaultValue={interview?.location ?? (mode === "phone" ? "Nhà tuyển dụng sẽ gọi điện cho bạn" : "")} />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="iv_who">Người phỏng vấn <span className="font-normal text-muted-foreground">(tùy chọn)</span></Label>
            <Input id="iv_who" name="interviewer" maxLength={255} placeholder="VD: Chị Lan — Trưởng phòng Nhân sự" defaultValue={interview?.interviewer ?? ""} />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="iv_msg">Lời nhắn cho ứng viên</Label>
            <Textarea id="iv_msg" name="message" rows={3} maxLength={2000}
              defaultValue={interview?.message ?? `Cảm ơn bạn đã ứng tuyển vị trí ${job}. Mời bạn tham gia phỏng vấn vòng ${round}. Bạn vui lòng xác nhận tham gia trên hệ thống; nếu không sắp xếp được, hãy chọn “Xin đổi lịch”.`} />
          </div>
          {conflict && (
            <div className="grid gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
              <span className="flex gap-2"><TriangleAlert className="mt-0.5 size-4 shrink-0" />{conflict}</span>
              <Button type="button" size="sm" variant="outline" className="w-fit" disabled={save.isPending}
                onClick={() => last && save.mutate({ ...last, force: true })}>Vẫn hẹn giờ này</Button>
            </div>
          )}
          <Button type="submit" disabled={save.isPending}>{save.isPending ? <LoaderCircle className="animate-spin" /> : <Send />}
            {interview ? "Lưu và báo ứng viên" : "Gửi lịch hẹn"}</Button>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function OfferDialog({ app, onClose }: { app: RecruiterApplication; onClose: () => void }) {
  const refresh = useRefresh()
  const job = app.job_title ?? "vị trí"
  const update = app.status === "offered"
  const save = useMutation({
    mutationFn: (b: Parameters<typeof api.sendOffer>[1]) => api.sendOffer(app.id, b),
    onSuccess: () => { toast.success(update ? "Đã cập nhật lời mời · ứng viên được báo" : "Đã gửi lời mời nhận việc · ứng viên được báo ngay"); refresh(); onClose() },
    onError: (e) => toast.error(e.message),
  })
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
    save.mutate({ salary: f.salary ? Number(f.salary) : null, start_date: f.start || null, deadline: f.deadline, message: f.message || null })
  }
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{update ? "Sửa / gia hạn lời mời nhận việc" : "Gửi lời mời nhận việc"}</DialogTitle>
          <DialogDescription>{job} · ứng viên tự nhận lời hoặc từ chối trước hạn trả lời</DialogDescription>
        </DialogHeader>
        <form className="grid gap-4" onSubmit={submit}>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="grid gap-2">
              <Label htmlFor="of_sal">Mức lương (triệu/tháng)</Label>
              <Input id="of_sal" name="salary" type="number" min={1} max={1000} step="0.5" placeholder="VD: 20" defaultValue={app.offer_salary ?? ""} />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="of_start">Ngày bắt đầu dự kiến</Label>
              <Input id="of_start" name="start" type="date" min={isoDate(new Date())} defaultValue={keep(app.offer_start) ?? isoDate(addDays(21))} />
            </div>
          </div>
          <div className="grid gap-2">
            <Label htmlFor="of_dl">Hạn trả lời</Label>
            <Input id="of_dl" name="deadline" type="date" required min={isoDate(new Date())} defaultValue={keep(app.offer_deadline) ?? isoDate(addDays(5))} />
            <span className="text-xs text-muted-foreground">Quá hạn, hệ thống báo cho cả hai bên; bạn quyết định gia hạn hay kết thúc.</span>
          </div>
          <div className="grid gap-2">
            <Label htmlFor="of_msg">Thư mời</Label>
            <Textarea id="of_msg" name="message" rows={4} maxLength={3000}
              defaultValue={app.offer_message ?? `Chúc mừng bạn! Sau quá trình phỏng vấn, chúng tôi trân trọng mời bạn đảm nhận vị trí ${job}. Thông tin chi tiết về lương và ngày bắt đầu như trên; bạn vui lòng phản hồi trên hệ thống trước hạn.`} />
          </div>
          <Button type="submit" disabled={save.isPending}>{save.isPending ? <LoaderCircle className="animate-spin" /> : <FileSignature />}
            {update ? "Cập nhật lời mời" : "Gửi lời mời"}</Button>
        </form>
      </DialogContent>
    </Dialog>
  )
}

const rejectLetter = (job: string, reason: string, withdraw?: boolean) => withdraw
  ? `Chúng tôi rất tiếc phải thông báo rút lại lời mời nhận việc vị trí ${job}. Cảm ơn bạn đã dành thời gian cho quá trình tuyển dụng và mong có dịp hợp tác trong tương lai.`
  : reason === "filled"
    ? `Cảm ơn bạn đã quan tâm và ứng tuyển vị trí ${job}. Vị trí này hiện đã tuyển đủ người nên chúng tôi chưa thể tiếp tục với hồ sơ của bạn. Chúng tôi sẽ lưu hồ sơ và liên hệ khi có vị trí phù hợp.`
    : `Cảm ơn bạn đã dành thời gian ứng tuyển vị trí ${job}. Sau khi cân nhắc kỹ, chúng tôi rất tiếc chưa thể tiếp tục với hồ sơ của bạn ở thời điểm này. Chúc bạn sớm tìm được công việc phù hợp và mong có dịp hợp tác trong tương lai.`

function RejectDialog({ ids, jobTitle, withdraw, initial, onClose }: {
  ids: number[]; jobTitle: string; withdraw?: boolean; initial?: RejectReason; onClose: () => void
}) {
  const refresh = useRefresh()
  const [reason, setReason] = useState<RejectReason>(initial ?? (withdraw ? "other" : "skills"))
  const [send, setSend] = useState(true)
  const [text, setText] = useState(rejectLetter(jobTitle || "này", initial ?? "skills", withdraw))
  const [edited, setEdited] = useState(false)
  const run = useMutation({
    mutationFn: () => {
      const extra = { reason, message: send ? text : undefined }
      return ids.length === 1 ? api.updateApplication(ids[0], { status: "rejected", ...extra }).then(() => ({ updated: 1, skipped: 0 }))
        : api.bulkStatus(ids, "rejected", extra)
    },
    onSuccess: (r) => {
      toast.success(`Đã ${withdraw ? "rút lời mời" : `từ chối ${r.updated} hồ sơ`}${send ? " · đã gửi thư cho ứng viên" : ""}${r.skipped ? ` · bỏ qua ${r.skipped} hồ sơ không thể từ chối` : ""}`)
      refresh(); onClose()
    },
    onError: (e) => toast.error(e.message),
  })
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{withdraw ? "Rút lời mời nhận việc" : ids.length > 1 ? `Từ chối ${ids.length} hồ sơ` : "Từ chối hồ sơ"}</DialogTitle>
          <DialogDescription>Lý do chỉ công ty bạn thấy (để thống kê, rà soát). Ứng viên chỉ nhận thư bên dưới.</DialogDescription>
        </DialogHeader>
        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label>Lý do (nội bộ)</Label>
            <div className="flex flex-wrap gap-2">
              {(Object.keys(REJECT_LABEL) as RejectReason[]).map((k) => (
                <button key={k} type="button" onClick={() => { setReason(k); if (!edited) setText(rejectLetter(jobTitle || "này", k, withdraw)) }}
                  className={cn("rounded-full border px-3 py-1 text-sm transition-colors", reason === k ? "border-primary bg-primary text-primary-foreground" : "hover:bg-muted")}>
                  {REJECT_LABEL[k]}
                </button>
              ))}
            </div>
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" className="size-4 accent-primary" checked={send} onChange={(e) => setSend(e.target.checked)} />
            Gửi thư cảm ơn / thông báo cho ứng viên
          </label>
          {send && <Textarea rows={5} maxLength={3000} value={text} onChange={(e) => { setText(e.target.value); setEdited(true) }} />}
          <p className="text-xs text-muted-foreground">Từ chối là quyết định của bạn; các vòng phỏng vấn còn chờ sẽ được hủy. Hồ sơ có thể mở lại sau.</p>
          <Button variant="destructive" disabled={run.isPending} onClick={() => run.mutate()}>
            {run.isPending ? <LoaderCircle className="animate-spin" /> : <Ban />}{withdraw ? "Rút lời mời" : "Xác nhận từ chối"}</Button>
        </div>
      </DialogContent>
    </Dialog>
  )
}

function ScorecardDialog({ interview, onClose }: { interview: Interview; onClose: () => void }) {
  const refresh = useRefresh()
  const old = interview.scorecard
  const [ratings, setRatings] = useState<Scorecard["ratings"]>(old?.ratings ?? {})
  const [rec, setRec] = useState<Recommendation | null>(old?.recommendation ?? null)
  const [comment, setComment] = useState(old?.comment ?? "")
  const done = CRITERIA.every((c) => ratings[c.key]) && rec
  const save = useMutation({
    mutationFn: () => api.saveScorecard(interview.id, { ratings, recommendation: rec!, comment }),
    onSuccess: () => { toast.success(`Đã lưu đánh giá vòng ${interview.round}`); refresh(); onClose() },
    onError: (e) => toast.error(e.message),
  })
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Phiếu đánh giá phỏng vấn vòng {interview.round}</DialogTitle>
          <DialogDescription>Nhận xét của người phỏng vấn — tách biệt với điểm phù hợp do thuật toán tính. Ứng viên không thấy phiếu này.</DialogDescription>
        </DialogHeader>
        <div className="grid gap-4">
          <div className="grid gap-3">
            {CRITERIA.map((c) => (
              <div key={c.key} className="flex flex-wrap items-center justify-between gap-2">
                <span className="grid text-sm"><span className="font-medium">{c.label}</span><span className="text-xs text-muted-foreground">{c.hint}</span></span>
                <span className="flex gap-1" role="radiogroup" aria-label={c.label}>
                  {[1, 2, 3, 4, 5].map((v) => (
                    <button key={v} type="button" role="radio" aria-checked={ratings[c.key] === v} aria-label={`${v} điểm`}
                      onClick={() => setRatings((r) => ({ ...r, [c.key]: v }))}
                      className={cn("grid size-8 place-items-center rounded-md border text-sm transition-colors",
                        (ratings[c.key] ?? 0) >= v ? "border-amber-300 bg-amber-50 text-amber-600" : "text-muted-foreground hover:bg-muted")}>
                      <Star className={cn("size-4", (ratings[c.key] ?? 0) >= v && "fill-amber-400")} />
                    </button>
                  ))}
                </span>
              </div>
            ))}
          </div>
          <div className="grid gap-2">
            <Label>Đề xuất</Label>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {(Object.keys(REC_LABEL) as Recommendation[]).map((k) => (
                <button key={k} type="button" onClick={() => setRec(k)}
                  className={cn("rounded-lg border px-2 py-2 text-sm transition-colors", rec === k ? cn(REC_STYLE[k], "border-transparent font-medium ring-2 ring-primary/30") : "hover:bg-muted")}>
                  {REC_LABEL[k]}
                </button>
              ))}
            </div>
          </div>
          <div className="grid gap-2">
            <Label htmlFor="sc_c">Nhận xét</Label>
            <Textarea id="sc_c" rows={3} maxLength={3000} value={comment} onChange={(e) => setComment(e.target.value)}
              placeholder="Điểm mạnh, điểm cần lưu ý, câu hỏi cho vòng sau…" />
          </div>
          <Button disabled={!done || save.isPending} onClick={() => save.mutate()}>
            {save.isPending ? <LoaderCircle className="animate-spin" /> : <Check />}Lưu đánh giá</Button>
        </div>
      </DialogContent>
    </Dialog>
  )
}

function SimpleConfirm({ title, description, confirmLabel, onConfirm, onClose, busy }: {
  title: string; description: ReactNode; confirmLabel: string; onConfirm: () => void; onClose: () => void; busy?: boolean
}) {
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader><DialogTitle>{title}</DialogTitle><DialogDescription>{description}</DialogDescription></DialogHeader>
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>Hủy</Button>
          <Button disabled={busy} onClick={onConfirm}>{busy && <LoaderCircle className="animate-spin" />}{confirmLabel}</Button>
        </div>
      </DialogContent>
    </Dialog>
  )
}

// ---------- hiển thị ----------
export function Stars({ value, className }: { value: number | null | undefined; className?: string }) {
  if (value == null) return null
  return (
    <span className={cn("inline-flex items-center gap-1 text-xs font-medium text-amber-700", className)} title={`Đánh giá phỏng vấn ${value.toFixed(1)}/5 (người phỏng vấn chấm)`}>
      <Star className="size-3.5 fill-amber-400 text-amber-500" />{value.toFixed(1)}
    </span>
  )
}

export function ResponseBadge({ r }: { r: string | null | undefined }) {
  if (r === "confirmed") return <Badge className="bg-emerald-50 text-emerald-700"><CircleCheck />Đã xác nhận</Badge>
  if (r === "reschedule") return <Badge className="bg-amber-100 text-amber-800"><TriangleAlert />Xin đổi lịch</Badge>
  return <Badge variant="outline" className="text-muted-foreground"><Clock />Chờ xác nhận</Badge>
}

export function interviewState(iv: Interview) {
  if (iv.status === "cancelled") return { label: "Đã hủy", cls: "bg-muted text-muted-foreground" }
  if (iv.status === "no_show") return { label: "Ứng viên vắng mặt", cls: "bg-rose-50 text-rose-700" }
  if (iv.result) return iv.result === "pass" ? { label: "Đạt vòng này", cls: "bg-emerald-100 text-emerald-800" } : { label: "Không đạt", cls: "bg-rose-50 text-rose-700" }
  if (iv.status === "done") return iv.scorecard ? { label: "Đã đánh giá", cls: "bg-emerald-50 text-emerald-700" } : { label: "Đã diễn ra", cls: "bg-slate-100 text-slate-700" }
  if (new Date(iv.at).getTime() > Date.now()) return { label: "Sắp diễn ra", cls: "bg-violet-50 text-violet-700" }
  return { label: "Chờ đánh giá", cls: "bg-amber-100 text-amber-800" }
}

export function Where({ iv }: { iv: Pick<Interview, "mode" | "location"> }) {
  const Icon = MODE_ICON[iv.mode] ?? MapPin
  return (
    <span className="flex min-w-0 items-start gap-1.5 break-all">
      <Icon className="mt-0.5 size-3.5 shrink-0" />
      {isUrl(iv.location) ? <a href={iv.location} target="_blank" rel="noreferrer" className="text-primary hover:underline">{iv.location}</a> : iv.location}
    </span>
  )
}

// các vòng phỏng vấn của một hồ sơ (trang chi tiết NTD)
export function InterviewRounds({ app, interviews, onAct }: {
  app: RecruiterApplication; interviews: Interview[]; onAct: (kind: Kind, iv?: Interview) => void
}) {
  const refresh = useRefresh()
  const cancel = useMutation({
    mutationFn: api.cancelRound,
    onSuccess: () => { toast.success("Đã hủy buổi phỏng vấn · ứng viên được báo"); refresh() },
    onError: (e) => toast.error(e.message),
  })
  if (!interviews.length) return <p className="text-sm text-muted-foreground">Chưa có vòng phỏng vấn nào.</p>
  return (
    <div className="grid gap-3">
      {[...interviews].reverse().map((iv) => {
        const st = interviewState(iv)
        const future = new Date(iv.at).getTime() > Date.now()
        const sc = iv.scorecard
        return (
          <div key={iv.id} className={cn("grid gap-2 rounded-lg border p-3 text-sm", iv.status === "cancelled" && "opacity-60")}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-medium">Vòng {iv.round}</span>
              <span className={cn("rounded-full px-2 py-0.5 text-xs font-medium", st.cls)}>{st.label}</span>
            </div>
            <div className="grid gap-1 text-muted-foreground">
              <span className="flex items-center gap-1.5 text-foreground"><CalendarClock className="size-3.5" />{fmtDateTime(iv.at)} · {iv.duration_min} phút</span>
              <Where iv={iv} />
              {iv.interviewer && <span className="text-xs">Người phỏng vấn: {iv.interviewer}</span>}
            </div>
            {iv.status === "scheduled" && (
              <div className="grid gap-1">
                <ResponseBadge r={iv.candidate_response} />
                {iv.response_note && <p className="rounded-md bg-amber-50 p-2 text-xs text-amber-900">“{iv.response_note}”</p>}
              </div>
            )}
            {sc && (
              <div className="grid gap-1.5 rounded-md bg-muted/50 p-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Stars value={sc.avg} />
                  <span className={cn("rounded-full px-2 py-0.5 text-xs font-medium", REC_STYLE[sc.recommendation])}>{REC_LABEL[sc.recommendation]}</span>
                </div>
                <div className="grid grid-cols-2 gap-x-3 text-xs text-muted-foreground">
                  {CRITERIA.map((c) => <span key={c.key}>{c.label}: <b className="text-foreground">{sc.ratings[c.key] ?? "—"}</b>/5</span>)}
                </div>
                {sc.comment && <p className="text-xs">“{sc.comment}”</p>}
                {sc.by && <span className="text-[11px] text-muted-foreground">{sc.by}{sc.at ? ` · ${fmtDate(sc.at)}` : ""}</span>}
              </div>
            )}
            {iv.notes && <p className="line-clamp-2 rounded-md border border-dashed p-2 text-xs text-muted-foreground">Ghi chú: {iv.notes}</p>}
            {iv.status !== "cancelled" && (
              <div className="flex flex-wrap gap-1.5">
                <Link to={`/recruiter/applications/${app.id}/interviews/${iv.id}`}
                  className="inline-flex h-6 items-center gap-1 rounded-md bg-primary px-2 text-xs font-medium text-primary-foreground hover:bg-primary/90">
                  <DoorOpen className="size-3.5" />Phòng phỏng vấn</Link>
                {iv.status === "scheduled" && future && <>
                  <Button size="xs" variant="outline" onClick={() => onAct("reschedule", iv)}><Pencil />Đổi lịch</Button>
                  <Button size="xs" variant="outline" disabled={cancel.isPending} onClick={() => cancel.mutate(iv.id)}><CircleX />Hủy</Button>
                </>}
                {!future && iv.status !== "no_show" && app.status !== "hired" && (
                  <Button size="xs" variant="outline" onClick={() => onAct("scorecard", iv)}><Star />{sc ? "Sửa đánh giá" : "Đánh giá"}</Button>
                )}
                <Button size="xs" variant="ghost" onClick={() => api.downloadIcs(iv.id).catch((e) => toast.error(e.message))}><Download />.ics</Button>
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}

const ACTOR_DOT: Record<string, string> = { recruiter: "bg-primary", candidate: "bg-emerald-500", system: "bg-slate-400" }
const ACTOR_LABEL: Record<string, string> = { recruiter: "Nhà tuyển dụng", candidate: "Ứng viên", system: "Hệ thống" }

export function TimelineList({ events, view }: { events: TimelineEvent[]; view: "recruiter" | "candidate" }) {
  if (!events.length) return <p className="text-sm text-muted-foreground">Chưa có hoạt động.</p>
  return (
    <ol className="relative grid gap-4 border-l pl-5">
      {[...events].reverse().map((e) => {
        const msg = e.data.message ? String(e.data.message) : null
        return (
          <li key={e.id} className="relative grid gap-1">
            <span className={cn("absolute -left-[26px] top-1 size-3 rounded-full ring-4 ring-background", ACTOR_DOT[e.actor] ?? "bg-slate-400")} />
            <span className={cn("text-sm", !e.public && "italic")}>{eventText(e, view)}
              {!e.public && <span className="ml-1.5 rounded bg-muted px-1 text-[10px] not-italic text-muted-foreground">nội bộ</span>}</span>
            {msg && <p className="flex gap-1.5 rounded-md bg-muted/60 p-2 text-xs text-muted-foreground"><MessageSquareText className="mt-0.5 size-3.5 shrink-0" />{msg}</p>}
            <span className="text-[11px] text-muted-foreground">{view === "recruiter" ? `${ACTOR_LABEL[e.actor] ?? e.actor} · ` : ""}{fmtDate(e.created_at)} {fmtTime(e.created_at)}</span>
          </li>
        )
      })}
    </ol>
  )
}

export const HistoryIcon = History
