// Thử thêm kỹ năng: ứng viên chọn kỹ năng còn thiếu -> thuật toán chấm lại các việc được gợi ý trên bản sao CV.
// Không sửa CV, không dùng AI chấm điểm — cùng bộ chấm điểm với gợi ý việc làm và xếp hạng ứng viên.
import { useMutation, useQuery } from "@tanstack/react-query"
import { ArrowRight, FileUp, FlaskConical, Info, LoaderCircle, Plus, Sparkles, Target, TrendingUp, X } from "lucide-react"
import { useState, type FormEvent } from "react"
import { Link } from "react-router-dom"
import { toast } from "sonner"

import { EmptyState, Loading, PageHeader, StatCard, categoryIcon } from "@/components/common"
import { Badge } from "@/components/ui/badge"
import { Button, buttonVariants } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { api, type CV, type WhatIf } from "@/lib/api"
import { pct } from "@/lib/labels"
import { cn } from "@/lib/utils"

const MAX = 10
const points = (d: number) => `${d >= 0 ? "+" : ""}${(Math.round(d * 1000) / 10).toLocaleString("vi-VN")} điểm`

export function SkillsLabPage() {
  const cvs = useQuery({ queryKey: ["cvs"], queryFn: api.myCVs })
  const cv = cvs.data?.find((c) => c.parse_status === "done" && c.parsed)
  if (cvs.isLoading) return <Loading />
  return (
    <>
      <PageHeader icon={FlaskConical} title="Thử thêm kỹ năng"
        description="Xem điểm phù hợp với các việc được gợi ý thay đổi thế nào nếu CV có thêm kỹ năng. Điểm do thuật toán tính lại trên bản sao CV — CV của bạn không bị thay đổi." />
      {cv ? <Lab cv={cv} /> : (
        <EmptyState icon={FlaskConical} title="Chưa có CV đã phân tích"
          description="Tải CV lên để hệ thống biết bạn đang có kỹ năng gì và gợi ý việc làm."
          action={<Link to="/cvs" className={buttonVariants()}><FileUp />Tải CV lên</Link>} />
      )}
    </>
  )
}

function Lab({ cv }: { cv: CV }) {
  const [picked, setPicked] = useState<string[]>([])
  const [text, setText] = useState("")
  const gains = useQuery({ queryKey: ["skill-gains", cv.id], queryFn: () => api.skillGains(cv.id, 10) })
  const run = useMutation({ mutationFn: (skills: string[]) => api.whatIf(cv.id, skills, 10), onError: (e: Error) => toast.error(e.message) })
  const have = new Set((cv.parsed?.technical_skills ?? []).map((s) => s.toLowerCase()))
  const maxGain = Math.max(0.0001, ...(gains.data ?? []).map((g) => g.avg_gain))

  const toggle = (s: string) => setPicked((p) => (p.includes(s) ? p.filter((x) => x !== s) : p.length < MAX ? [...p, s] : p))
  const addTyped = () => {
    const s = text.trim().toLowerCase()
    if (!s) return
    if (have.has(s)) toast.info(`CV đã có kỹ năng “${s}”`)
    else if (!picked.includes(s) && picked.length < MAX) setPicked([...picked, s])
    setText("")
  }
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (picked.length) run.mutate(picked)
  }

  return (
    <div className="grid gap-6 xl:grid-cols-5">
      <div className="grid content-start gap-6 xl:col-span-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><TrendingUp className="size-5 text-primary" />Kỹ năng đáng bổ sung nhất</CardTitle>
            <CardDescription>Kỹ năng còn thiếu hay gặp nhất ở 10 việc hợp với bạn, xếp theo mức điểm trung bình tăng khi thêm riêng từng kỹ năng.</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-2">
            {gains.isLoading && <Loading label="Đang tính…" />}
            {gains.data?.length === 0 && <p className="text-sm text-muted-foreground">Bạn đã đáp ứng các kỹ năng được ghi trong những việc được gợi ý.</p>}
            {gains.data?.map((g) => {
              const on = picked.includes(g.skill)
              return (
                <button key={g.skill} type="button" onClick={() => toggle(g.skill)} aria-pressed={on}
                  className={cn("grid gap-1.5 rounded-lg border p-3 text-left transition-colors hover:bg-muted/60", on && "border-primary bg-primary/5")}>
                  <div className="flex items-center justify-between gap-2">
                    <span className="min-w-0 truncate font-medium">{g.skill}</span>
                    <span className="shrink-0 text-sm font-semibold text-emerald-600">{points(g.avg_gain)}</span>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-muted">
                    <div className="h-full rounded-full bg-emerald-500" style={{ width: `${Math.max(4, (g.avg_gain / maxGain) * 100)}%` }} />
                  </div>
                  <span className="text-xs text-muted-foreground">Cần ở {g.jobs_requiring}/{g.jobs} việc · tăng tối đa {points(g.max_gain)} ở một việc</span>
                </button>
              )
            })}
          </CardContent>
        </Card>
      </div>

      <div className="grid content-start gap-6 xl:col-span-3">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><FlaskConical className="size-5 text-primary" />Kỹ năng muốn thử</CardTitle>
            <CardDescription>Chọn ở danh sách bên cạnh hoặc tự nhập (tối đa {MAX}).</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={submit} className="grid gap-3">
              <div className="flex gap-2">
                <Input value={text} onChange={(e) => setText(e.target.value)} placeholder="Ví dụ: power bi, docker, tiếng anh giao tiếp…" maxLength={60}
                  aria-label="Kỹ năng muốn thử" onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addTyped() } }} />
                <Button variant="outline" onClick={addTyped} disabled={!text.trim() || picked.length >= MAX}><Plus />Thêm</Button>
              </div>
              <div className="flex min-h-8 flex-wrap gap-2">
                {picked.length === 0 && <span className="text-sm text-muted-foreground">Chưa chọn kỹ năng nào.</span>}
                {picked.map((s) => (
                  <Badge key={s} variant="secondary" className="gap-1 py-1 pl-2.5 pr-1 text-sm">
                    {s}
                    <button type="button" onClick={() => toggle(s)} aria-label={`Bỏ ${s}`} className="rounded-full p-0.5 hover:bg-background"><X className="size-3" /></button>
                  </Badge>
                ))}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Button type="submit" disabled={!picked.length || run.isPending}>
                  {run.isPending ? <LoaderCircle className="animate-spin" /> : <Sparkles />}Tính lại điểm
                </Button>
                {picked.length > 0 && <Button variant="ghost" onClick={() => { setPicked([]); run.reset() }}>Bỏ chọn tất cả</Button>}
              </div>
            </form>
          </CardContent>
        </Card>
        {run.data && <Result r={run.data} />}
        <p className="flex items-start gap-2 text-xs text-muted-foreground">
          <Info className="mt-0.5 size-3.5 shrink-0" />
          Đây là mô phỏng để định hướng học tập. Chỉ ghi vào CV những kỹ năng bạn thực sự có — nhà tuyển dụng vẫn là người quyết định.
        </p>
      </div>
    </div>
  )
}

function Result({ r }: { r: WhatIf }) {
  const s = r.summary
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard icon={Target} label="Điểm trung bình hiện tại" value={pct(s.avg_before)} />
        <StatCard icon={TrendingUp} tone="green" label="Sau khi thêm" value={pct(s.avg_after)} hint={points(s.avg_after - s.avg_before)} />
        <StatCard icon={Sparkles} tone="violet" label="Việc được tăng điểm" value={`${s.improved}/${s.jobs}`} />
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Điểm từng việc thay đổi</CardTitle>
          <CardDescription>Đã thử thêm: {r.added.join(", ")}</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3">
          {r.items.map((x) => {
            const Icon = categoryIcon(x.job.category)
            return (
              <div key={x.job.id} className="grid gap-2 rounded-lg border p-3">
                <div className="flex items-start justify-between gap-3">
                  <Link to={`/jobs/${x.job.id}`} className="flex min-w-0 items-center gap-2 font-medium hover:text-primary">
                    <Icon className="size-4 shrink-0 text-muted-foreground" /><span className="truncate">{x.job.title}</span>
                  </Link>
                  <span className={cn("shrink-0 rounded-full px-2 py-0.5 text-xs font-semibold",
                    x.delta > 0.0005 ? "bg-emerald-50 text-emerald-700" : "bg-muted text-muted-foreground")}>{points(x.delta)}</span>
                </div>
                <div className="flex items-center gap-2 text-sm">
                  <span className="w-10 text-right tabular-nums text-muted-foreground">{pct(x.before)}</span>
                  <div className="relative h-2 flex-1 overflow-hidden rounded-full bg-muted">
                    <div className="absolute inset-y-0 left-0 rounded-full bg-emerald-400" style={{ width: pct(x.after) }} />
                    <div className="absolute inset-y-0 left-0 rounded-full bg-primary" style={{ width: pct(Math.min(x.before, x.after)) }} />
                  </div>
                  <ArrowRight className="size-3.5 text-muted-foreground" />
                  <span className="w-10 tabular-nums font-semibold">{pct(x.after)}</span>
                </div>
                {(x.newly_matched.length > 0 || x.still_missing.length > 0) && (
                  <div className="flex flex-wrap gap-1.5 text-xs">
                    {x.newly_matched.map((m) => <Badge key={m} className="bg-emerald-100 text-emerald-800 hover:bg-emerald-100">+ {m}</Badge>)}
                    {x.still_missing.slice(0, 5).map((m) => <Badge key={m} variant="outline" className="text-muted-foreground">thiếu {m}</Badge>)}
                  </div>
                )}
              </div>
            )
          })}
        </CardContent>
      </Card>
    </>
  )
}
