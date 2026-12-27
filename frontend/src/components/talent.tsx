// Tìm ứng viên tiềm năng cho một tin (NTD): ứng viên đã cho phép tìm thấy hồ sơ, chưa nộp vào tin, xếp bằng thuật toán
// so khớp. Chỉ bản ẩn danh (kỹ năng, kinh nghiệm, học vấn, nhóm ngành, điểm có giải thích). Lời mời: ứng viên tự quyết định.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { CircleCheck, CircleX, EyeOff, GraduationCap, Hourglass, Send, Sparkles, UserSearch } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"

import { EmptyState, Loading, ScoreRing } from "@/components/common"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { api, type Invitation, type Job, type TalentCandidate } from "@/lib/api"
import { EDU_LABEL, INVITE_LABEL, PART_LABEL, categoryName, months, pct, timeAgo } from "@/lib/labels"

const INVITE_STYLE: Record<Invitation["status"], string> = {
  sent: "bg-sky-50 text-sky-700", applied: "bg-emerald-50 text-emerald-700", declined: "bg-muted text-muted-foreground",
}
const INVITE_ICON = { sent: Hourglass, applied: CircleCheck, declined: CircleX }

export function InviteBadge({ inv }: { inv: Invitation }) {
  const Icon = INVITE_ICON[inv.status]
  return <Badge className={INVITE_STYLE[inv.status]}><Icon />{INVITE_LABEL[inv.status]}</Badge>
}

export function TalentPool({ job }: { job: Job }) {
  const qc = useQueryClient()
  const [target, setTarget] = useState<TalentCandidate | null>(null)
  const q = useQuery({ queryKey: ["talent", job.id], queryFn: () => api.talent(job.id) })
  const d = q.data
  const closed = !job.is_open || (!!job.deadline && job.deadline < new Date().toISOString().slice(0, 10))
  const counts = { sent: 0, applied: 0, declined: 0 }
  for (const i of d?.invited ?? []) counts[i.status]++
  return (
    <>
      <div className="flex items-start gap-2 rounded-lg border border-blue-100 bg-blue-50/60 p-3 text-sm text-blue-900">
        <EyeOff className="mt-0.5 size-4 shrink-0" />
        <span>Chỉ hiện ứng viên <b>đã cho phép nhà tuyển dụng tìm thấy hồ sơ</b> và chưa nộp vào tin này, xếp theo mức phù hợp do thuật toán
          tính (cùng cách chấm với hồ sơ ứng tuyển). Bạn chỉ thấy bản ẩn danh; ứng viên nhận lời mời và tự quyết định có nộp hồ sơ hay không.</span>
      </div>
      {q.isLoading && <Loading label="Đang tìm ứng viên phù hợp…" />}
      {d && (
        <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-sm text-muted-foreground">
          <span><b className="text-foreground tabular-nums">{d.pool}</b> ứng viên đang mở hồ sơ</span>
          <span>Đã mời <b className="text-foreground tabular-nums">{d.invited.length}</b>
            {d.invited.length > 0 && <> · {counts.applied} đã nộp · {counts.sent} chờ trả lời · {counts.declined} không quan tâm</>}</span>
          <span>Còn <b className="text-foreground tabular-nums">{d.invite_left}</b> lượt mời cho tin này</span>
        </div>
      )}
      {d && !d.ready && <EmptyState icon={Hourglass} title="Tin đang được phân tích" description="Hệ thống đang mã hóa nội dung tin, thử lại sau ít giây." />}
      {d?.ready && d.candidates.length === 0 && (
        <EmptyState icon={UserSearch} title="Chưa có ứng viên tiềm năng"
          description="Chưa có ứng viên nào (ngoài những người đã nộp) cho phép nhà tuyển dụng tìm thấy hồ sơ." />
      )}
      <div className="grid gap-3" data-testid="talent-list">
        {d?.candidates.map((t, i) => (
          <TalentRow key={t.cv_id} t={t} rank={i + 1} closed={closed} noLeft={d.invite_left <= 0} onInvite={() => setTarget(t)} />
        ))}
      </div>
      <InviteDialog key={target?.cv_id ?? 0} job={job} target={target} onClose={() => setTarget(null)}
        onSent={() => { qc.invalidateQueries({ queryKey: ["talent", job.id] }); setTarget(null) }} />
    </>
  )
}

function TalentRow({ t, rank, closed, noLeft, onInvite }: {
  t: TalentCandidate; rank: number; closed: boolean; noLeft: boolean; onInvite: () => void
}) {
  const b = t.breakdown
  const p = t.profile
  const other = p.technical_skills.filter((s) => !b.matched_skills.includes(s.toLowerCase())).slice(0, 6)
  return (
    <Card className="transition-shadow hover:shadow-md">
      <CardContent className="flex flex-wrap items-center gap-4">
        <span className="grid size-8 shrink-0 place-items-center rounded-full bg-muted text-sm font-semibold">#{rank}</span>
        <ScoreRing value={t.score} />
        <div className="grid min-w-0 flex-1 basis-72 gap-1.5">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="font-medium">Ứng viên ẩn danh · hồ sơ #{t.cv_id}</span>
            {p.title && <span className="truncate text-sm text-muted-foreground">{p.title}</span>}
            {t.invite && <InviteBadge inv={t.invite} />}
          </div>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-0.5 text-xs text-muted-foreground">
            <span>{p.total_experience_months ? `${months(p.total_experience_months)} kinh nghiệm` : "Chưa ghi nhận kinh nghiệm"}</span>
            <span className="inline-flex items-center gap-1"><GraduationCap className="size-3.5" />{EDU_LABEL[p.education_level ?? ""] ?? "Chưa rõ học vấn"}</span>
            {t.categories[0] && <span>Nhóm ngành gần nhất: {categoryName(t.categories[0].category)}</span>}
            {p.languages.length > 0 && <span>Ngoại ngữ: {p.languages.slice(0, 3).join(", ")}</span>}
          </div>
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
            {b.missing_skills.slice(0, 4).map((s) => <Badge key={s} variant="outline" className="text-muted-foreground"><CircleX />{s}</Badge>)}
            {other.map((s) => <Badge key={s} variant="secondary">{s}</Badge>)}
          </div>
        </div>
        <div className="flex flex-col items-end gap-1">
          {t.invite ? <span className="text-xs text-muted-foreground">mời {timeAgo(t.invite.created_at)}</span> : (
            <Button size="sm" onClick={onInvite} disabled={closed || noLeft}
              title={closed ? "Tin đã đóng hoặc hết hạn nộp" : noLeft ? "Đã hết lượt mời cho tin này" : "Gửi lời mời ứng tuyển"}>
              <Send />Mời ứng tuyển</Button>
          )}
        </div>
      </CardContent>
    </Card>
  )
}

function InviteDialog({ job, target, onClose, onSent }: { job: Job; target: TalentCandidate | null; onClose: () => void; onSent: () => void }) {
  const [msg, setMsg] = useState("")
  const send = useMutation({
    mutationFn: () => api.invite(job.id, target!.cv_id, msg.trim() || null),
    onSuccess: () => { toast.success("Đã gửi lời mời — ứng viên nhận thông báo ngay"); onSent() },
    onError: (e) => toast.error(e.message),
  })
  const open = !!target
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader><DialogTitle>Mời ứng tuyển · {job.title}</DialogTitle></DialogHeader>
        {target && (
          <form className="grid gap-3" onSubmit={(e) => { e.preventDefault(); send.mutate() }}>
            <div className="flex items-center gap-3 rounded-lg border bg-muted/40 p-3 text-sm">
              <ScoreRing value={target.score} size={44} stroke={5} />
              <div className="grid gap-0.5">
                <span className="font-medium">Ứng viên ẩn danh · hồ sơ #{target.cv_id}</span>
                <span className="text-xs text-muted-foreground">Khớp {target.breakdown.matched_skills.length}/{job.skills.length || 0} kỹ năng yêu cầu</span>
              </div>
            </div>
            <div className="grid gap-1.5">
              <Label htmlFor="invite-msg">Lời nhắn <span className="font-normal text-muted-foreground">(không bắt buộc)</span></Label>
              <Textarea id="invite-msg" rows={4} maxLength={1000} value={msg} onChange={(e) => setMsg(e.target.value)}
                placeholder="vd: Hồ sơ của bạn phù hợp với vị trí này, mời bạn xem tin và nộp hồ sơ nếu quan tâm." />
            </div>
            <p className="flex items-start gap-1.5 text-xs text-muted-foreground"><Sparkles className="mt-0.5 size-3.5 shrink-0" />
              Ứng viên thấy tên tin, công ty và lời nhắn. Danh tính ứng viên chỉ hiện khi họ nộp hồ sơ và bạn mời phỏng vấn.</p>
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={onClose}>Hủy</Button>
              <Button type="submit" disabled={send.isPending}><Send />Gửi lời mời</Button>
            </div>
          </form>
        )}
      </DialogContent>
    </Dialog>
  )
}
