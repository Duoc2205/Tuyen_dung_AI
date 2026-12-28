import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  Bot, BriefcaseBusiness, Building2, ChartColumn, Copy, Cpu, Database, ExternalLink, FileText, Globe, KeyRound, Layers, Lightbulb, LoaderCircle, Pencil, Plus, RefreshCw, Search, Send,
  ShieldCheck, Trash2, TrendingUp, UserPlus, Users, Tags} from "lucide-react"
import { useState, type FormEvent, type ReactNode } from "react"
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"
import { toast } from "sonner"

import { ConfirmButton, EmptyState, Loading, PageHeader, StatCard, categoryIcon } from "@/components/common"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { FunnelCard, OffersCard, TimingCard } from "@/components/report"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { api, type Category, type Role, type User } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { PARSE_LABEL, ROLE_LABEL, SOURCE_LABEL, STATUS_BAR, STATUS_LABEL, STATUS_ORDER, categoryName, pct, salary, timeAgo, titleCase } from "@/lib/labels"
import { cn } from "@/lib/utils"

const nf = (n?: number | null) => (n ?? 0).toLocaleString("vi-VN")
const sum = (o?: Record<string, number>) => Object.values(o ?? {}).reduce((a, b) => a + b, 0)
const ROLE_STYLE: Record<string, string> = {
  candidate: "bg-blue-50 text-blue-700", recruiter: "bg-violet-50 text-violet-700", admin: "bg-amber-50 text-amber-800",
}
const SERIES = [
  { key: "users", name: "Đăng ký", color: "var(--color-chart-1)" },
  { key: "cvs", name: "CV tải lên", color: "var(--color-chart-2)" },
  { key: "applications", name: "Ứng tuyển", color: "var(--color-chart-4)" },
] as const

// nhóm nút chọn dạng "viên thuốc" có số đếm (lọc nhanh)
function Chips<T extends string>({ value, onChange, items }: { value: T; onChange: (v: T) => void; items: { key: T; label: ReactNode; count?: number }[] }) {
  return (
    <div className="flex flex-wrap gap-2">
      {items.map((it) => (
        <button key={it.key} type="button" onClick={() => onChange(it.key)}
          className={cn("flex items-center gap-2 rounded-full border px-3 py-1 text-sm transition-colors",
            value === it.key ? "border-primary bg-primary text-primary-foreground" : "bg-background hover:border-primary/50")}>
          {it.label}
          {it.count != null && <span className={cn("rounded-full px-1.5 text-xs tabular-nums", value === it.key ? "bg-white/20" : "bg-muted")}>{nf(it.count)}</span>}
        </button>
      ))}
    </div>
  )
}

function Bar({ value, max, className }: { value: number; max: number; className?: string }) {
  return (
    <div className="h-2 overflow-hidden rounded-full bg-muted">
      <div className={cn("h-full rounded-full bg-primary", className)} style={{ width: `${max ? (value / max) * 100 : 0}%` }} />
    </div>
  )
}

function Initials({ name, role }: { name: string; role: string }) {
  const t = name.trim().split(/\s+/)
  return (
    <span className={cn("grid size-9 shrink-0 place-items-center rounded-full text-xs font-semibold", ROLE_STYLE[role] ?? "bg-muted")}>
      {((t.length > 1 ? t[t.length - 2][0] : "") + (t[t.length - 1]?.[0] ?? "?")).toUpperCase()}
    </span>
  )
}

export function AdminDashboard() {
  const [days, setDays] = useState(30)
  const s = useQuery({ queryKey: ["stats", days], queryFn: () => api.stats(days) })
  const d = s.data
  const timeline = d?.timeline.map((t) => ({ ...t, label: t.date.slice(5).split("-").reverse().join("/") }))
  const period = (k: "users" | "cvs" | "applications") => d?.timeline.reduce((a, t) => a + t[k], 0) ?? 0
  const cats = Object.entries(d?.jobs_by_category ?? {}).filter(([k]) => k !== "None").sort((a, b) => b[1] - a[1])
  const catMax = cats[0]?.[1] ?? 0
  const apps = sum(d?.applications_by_status), cvs = sum(d?.cvs_by_status), users = sum(d?.users_by_role)
  const statusMax = Math.max(0, ...Object.values(d?.applications_by_status ?? {}))
  const pipeline = ["done", "processing", "pending", "failed"] as const
  const answers = sum(d?.chat.by_source)
  return (
    <>
      <section className="relative overflow-hidden rounded-2xl bg-hero p-6 md:p-8">
        <div className="absolute -right-20 -top-20 size-64 rounded-full bg-indigo-500/20" aria-hidden />
        <div className="relative grid gap-1">
          <span className="flex items-center gap-2 text-sm text-white/70"><ShieldCheck className="size-4" />Bảng điều khiển quản trị</span>
          <h1 className="text-2xl font-bold tracking-tight md:text-3xl">Thống kê hệ thống</h1>
          <p className="text-white/80">
            {d ? <>{nf(users)} tài khoản · {nf(d.companies)} công ty · {nf(d.jobs_open)} tin đang mở · {nf(apps)} hồ sơ ứng tuyển</> : "Đang tải…"}
          </p>
        </div>
      </section>

      <div className="grid grid-cols-2 gap-3 md:gap-4 xl:grid-cols-4">
        <StatCard icon={Users} label="Tài khoản" value={nf(users)}
          hint={`${nf(d?.users_by_role.candidate)} ứng viên · ${nf(d?.users_by_role.recruiter)} NTD${d?.users_locked ? ` · ${d.users_locked} bị khóa` : ""}`} />
        <StatCard icon={BriefcaseBusiness} label="Tin đang mở" value={nf(d?.jobs_open)}
          hint={`${nf(d?.jobs_by_source.vietjobs)} VietJobs · ${nf(d?.jobs_by_source.user)} NTD đăng`} tone="green" />
        <StatCard icon={FileText} label="CV đã tải" value={nf(cvs)} hint={`${nf(d?.cvs_by_status.done)} đã phân tích · ${nf(d?.cvs_by_status.failed)} lỗi`} tone="violet" />
        <StatCard icon={Send} label="Hồ sơ ứng tuyển" value={nf(apps)} hint={`điểm phù hợp TB ${d?.avg_score != null ? pct(d.avg_score) : "—"}`} tone="amber" />
      </div>

      <div className="grid gap-6 xl:grid-cols-5">
        <Card className="xl:col-span-3">
          <CardHeader className="flex flex-wrap items-start justify-between gap-3">
            <div><CardTitle className="flex items-center gap-2"><TrendingUp className="size-5 text-primary" />Hoạt động theo ngày</CardTitle>
              <CardDescription>Đăng ký mới, CV tải lên, hồ sơ ứng tuyển</CardDescription></div>
            <Chips value={String(days)} onChange={(v) => setDays(Number(v))}
              items={[7, 30, 90].map((x) => ({ key: String(x), label: `${x} ngày` }))} />
          </CardHeader>
          <CardContent className="grid gap-3">
            <div className="flex flex-wrap gap-x-6 gap-y-1">
              {SERIES.map((x) => (
                <div key={x.key} className="flex items-center gap-2 text-sm">
                  <span className="size-2.5 rounded-full" style={{ background: x.color }} />
                  <span className="text-muted-foreground">{x.name}</span><b className="tabular-nums">{nf(period(x.key))}</b>
                </div>
              ))}
            </div>
            <div className="h-64">
              {s.isLoading ? <Loading /> : (
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={timeline} margin={{ left: -20, right: 8 }}>
                    <defs>{SERIES.map((x) => (
                      <linearGradient key={x.key} id={`fill-${x.key}`} x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor={x.color} stopOpacity={0.3} /><stop offset="100%" stopColor={x.color} stopOpacity={0} />
                      </linearGradient>))}
                    </defs>
                    <CartesianGrid vertical={false} strokeOpacity={0.3} />
                    <XAxis dataKey="label" fontSize={11} tickLine={false} minTickGap={16} />
                    <YAxis allowDecimals={false} fontSize={11} tickLine={false} axisLine={false} />
                    <Tooltip />
                    {SERIES.map((x) => <Area key={x.key} type="monotone" dataKey={x.key} name={x.name} stroke={x.color} strokeWidth={2} fill={`url(#fill-${x.key})`} />)}
                  </AreaChart>
                </ResponsiveContainer>
              )}
            </div>
          </CardContent>
        </Card>

        <Card className="xl:col-span-2">
          <CardHeader><CardTitle className="flex items-center gap-2"><Cpu className="size-5 text-violet-600" />Xử lý AI</CardTitle>
            <CardDescription>CV được ẩn danh trước khi phân tích và trước khi gửi LLM</CardDescription></CardHeader>
          <CardContent className="grid gap-4 text-sm">
            <div className="grid gap-2">
              <span className="text-xs font-medium text-muted-foreground uppercase">Phân tích CV</span>
              <div className="flex h-2.5 overflow-hidden rounded-full bg-muted">
                {cvs > 0 && pipeline.map((k) => d?.cvs_by_status[k] ? (
                  <div key={k} title={`${PARSE_LABEL[k]}: ${d.cvs_by_status[k]}`} style={{ width: `${(d.cvs_by_status[k] / cvs) * 100}%` }}
                    className={{ done: "bg-emerald-500", processing: "bg-blue-400", pending: "bg-slate-300", failed: "bg-rose-400" }[k]} />
                ) : null)}
              </div>
              <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-muted-foreground">
                {pipeline.map((k) => <span key={k}>{PARSE_LABEL[k]}: <b className="text-foreground">{nf(d?.cvs_by_status[k])}</b></span>)}
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div className="rounded-lg border p-3"><div className="text-xs text-muted-foreground">Trích xuất bằng bộ quy tắc</div>
                <div className="text-xl font-semibold tabular-nums">{nf(d?.cvs_by_method.rule)}</div></div>
              <div className="rounded-lg border p-3"><div className="text-xs text-muted-foreground">LLM + kiểm tra trích dẫn</div>
                <div className="text-xl font-semibold tabular-nums">{nf(d?.cvs_by_method.llm)}</div></div>
            </div>
            <div className="flex items-center gap-3 rounded-lg bg-muted/50 p-3">
              <span className="grid size-9 place-items-center rounded-lg bg-violet-100 text-violet-700"><Bot className="size-5" /></span>
              <div className="grid">
                <span><b className="tabular-nums">{nf(d?.chat.questions)}</b> câu hỏi gửi trợ lý AI</span>
                <span className="text-xs text-muted-foreground">
                  {answers ? `${Math.round(((d?.chat.by_source.rule ?? 0) / answers) * 100)}% trả lời ở chế độ cơ bản (không gọi LLM)` : "Chưa có hội thoại"}
                </span>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 xl:grid-cols-5">
        <Card className="xl:col-span-3">
          <CardHeader><CardTitle className="flex items-center gap-2"><Layers className="size-5 text-primary" />Tin tuyển dụng theo nhóm ngành</CardTitle>
            <CardDescription>{cats.length} nhóm ngành · tính cả tin đã đóng</CardDescription></CardHeader>
          <CardContent className="grid gap-x-8 gap-y-2.5 sm:grid-cols-2">
            {cats.map(([k, v]) => {
              const Icon = categoryIcon(k)
              return (
                <div key={k} className="grid min-w-0 gap-1">
                  <div className="flex min-w-0 items-center gap-2 text-sm">
                    <Icon className="size-4 shrink-0 text-muted-foreground" /><span className="min-w-0 truncate" title={categoryName(k)}>{categoryName(k)}</span>
                    <span className="ml-auto shrink-0 tabular-nums text-muted-foreground">{nf(v)}</span>
                  </div>
                  <Bar value={v} max={catMax} />
                </div>
              )
            })}
          </CardContent>
        </Card>
        <Card className="xl:col-span-2">
          <CardHeader><CardTitle className="flex items-center gap-2"><ChartColumn className="size-5 text-primary" />Hồ sơ theo trạng thái</CardTitle>
            <CardDescription>{nf(apps)} hồ sơ trên toàn hệ thống</CardDescription></CardHeader>
          <CardContent className="grid gap-3">
            {STATUS_ORDER.map((k) => (
              <div key={k} className="grid gap-1">
                <div className="flex justify-between text-sm"><span>{STATUS_LABEL[k]}</span><span className="tabular-nums text-muted-foreground">{nf(d?.applications_by_status[k])}</span></div>
                <Bar value={d?.applications_by_status[k] ?? 0} max={statusMax} className={STATUS_BAR[k]} />
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      {d && d.pipeline.applications > 0 && (  // quy trình tuyển dụng toàn hệ thống — cùng cách tính với báo cáo của NTD
        <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
          <FunnelCard r={d.pipeline} />
          <TimingCard r={d.pipeline} />
          <OffersCard r={d.pipeline} className="md:col-span-2 xl:col-span-1" />
        </div>
      )}

      <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
        <Card>
          <CardHeader><CardTitle className="flex items-center gap-2"><Lightbulb className="size-5 text-amber-600" />Cung – cầu kỹ năng</CardTitle>
            <CardDescription>Kỹ năng được tin đang mở yêu cầu nhiều nhất và tỷ lệ CV có kỹ năng đó</CardDescription></CardHeader>
          <CardContent className="grid gap-2.5">
            {d?.skills_gap.map((g) => (
              <div key={g.skill} className="grid gap-1">
                <div className="flex items-baseline justify-between gap-2 text-sm">
                  <span className="truncate font-medium">{g.skill}</span>
                  <span className="shrink-0 text-xs text-muted-foreground">{nf(g.jobs)} tin · {g.cv_share != null ? `${pct(g.cv_share)} CV có` : "chưa có CV"}</span>
                </div>
                <Bar value={g.cv_share ?? 0} max={1} className="bg-amber-400" />
              </div>
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle className="flex items-center gap-2"><UserPlus className="size-5 text-primary" />Đăng ký gần đây</CardTitle></CardHeader>
          <CardContent className="grid gap-1">
            {d?.recent_users.map((u) => (
              <div key={u.id} className="flex items-center gap-3 rounded-lg p-1.5">
                <Initials name={u.full_name} role={u.role} />
                <div className="grid min-w-0 flex-1">
                  <span className="truncate text-sm font-medium">{u.full_name}</span>
                  <span className="truncate text-xs text-muted-foreground">{u.email}</span>
                </div>
                <div className="grid shrink-0 justify-items-end gap-0.5">
                  <Badge className={ROLE_STYLE[u.role]}>{ROLE_LABEL[u.role]}</Badge>
                  <span className="text-[11px] text-muted-foreground">{timeAgo(u.created_at)}</span>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle className="flex items-center gap-2"><Building2 className="size-5 text-primary" />Công ty tuyển dụng</CardTitle>
            <CardDescription>Nhiều hồ sơ ứng tuyển nhất</CardDescription></CardHeader>
          <CardContent className="grid gap-2">
            {d?.top_companies.length === 0 && <p className="text-sm text-muted-foreground">Chưa có công ty nào đăng tin.</p>}
            {d?.top_companies.map((c, i) => (
              <div key={c.name + i} className="flex items-center gap-3 rounded-lg border p-2.5">
                <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-primary/10 text-sm font-semibold text-primary">{i + 1}</span>
                <div className="grid min-w-0 flex-1">
                  <span className="truncate text-sm font-medium">{c.name}</span>
                  <span className="text-xs text-muted-foreground">{nf(c.jobs)} tin · {nf(c.applications)} hồ sơ</span>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </>
  )
}

// tài khoản NTD đã xóa theo yêu cầu: giữ dòng để tin cũ còn người đăng, không thao tác gì thêm
const deleted = (u: User) => u.email.endsWith("@deleted.example.com")

export function AdminUsers() {
  const qc = useQueryClient()
  const { user: me } = useAuth()
  const [q, setQ] = useState("")
  const [role, setRole] = useState<Role | "all" | "locked">("all")
  const [page, setPage] = useState(1)
  const users = useQuery({ queryKey: ["users"], queryFn: api.users })
  const toggle = useMutation({
    mutationFn: ({ id, active }: { id: number; active: boolean }) => api.setUserActive(id, active),
    onSuccess: (u) => { toast(u.is_active ? "Đã mở khóa tài khoản" : "Đã khóa tài khoản"); qc.invalidateQueries({ queryKey: ["users"] }) },
    onError: (e) => toast.error(e.message),
  })
  // quên mật khẩu (hệ thống không gửi email): quản trị cấp mật khẩu tạm, chỉ hiện một lần
  const [temp, setTemp] = useState<{ name: string; email: string; pw: string } | null>(null)
  const reset = useMutation({
    mutationFn: (u: User) => api.resetUserPassword(u.id).then((r) => ({ name: u.full_name, email: u.email, pw: r.temp_password })),
    onSuccess: setTemp,
    onError: (e) => toast.error(e.message),
  })
  const remove = useMutation({
    mutationFn: api.deleteUser,
    onSuccess: () => { toast("Đã xóa tài khoản theo yêu cầu"); qc.invalidateQueries({ queryKey: ["users"] }) },
    onError: (e) => toast.error(e.message),
  })
  const all = users.data ?? []
  const list = all.filter((u) => (role === "all" || (role === "locked" ? !u.is_active : u.role === role))
    && (!q || `${u.full_name} ${u.email}`.toLowerCase().includes(q.toLowerCase())))
  const PER = 20
  const pages = Math.max(1, Math.ceil(list.length / PER))
  const cur = Math.min(page, pages)
  const pick = (v: typeof role) => { setRole(v); setPage(1) }
  return (
    <>
      <PageHeader icon={Users} title="Người dùng" description="Khóa tài khoản vi phạm, cấp mật khẩu tạm khi người dùng quên mật khẩu, xóa tài khoản theo yêu cầu (NĐ 13/2023)." />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Chips value={role} onChange={pick} items={[
          { key: "all", label: "Tất cả", count: all.length },
          ...(["candidate", "recruiter", "admin"] as const).map((r) => ({ key: r, label: ROLE_LABEL[r], count: all.filter((u) => u.role === r).length })),
          { key: "locked", label: "Bị khóa", count: all.filter((u) => !u.is_active).length },
        ]} />
        <div className="relative w-full sm:w-72">
          <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input className="pl-9" placeholder="Tìm theo họ tên, email…" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} />
        </div>
      </div>
      <Card className="gap-0 py-0">
        <Table>
          <TableHeader>
            <TableRow><TableHead className="pl-4">Tài khoản</TableHead><TableHead>Vai trò</TableHead><TableHead>Ngày tạo</TableHead><TableHead>Trạng thái</TableHead><TableHead /></TableRow>
          </TableHeader>
          <TableBody>
            {list.slice((cur - 1) * PER, cur * PER).map((u) => (
              <TableRow key={u.id} className={cn(!u.is_active && "bg-rose-50/40")}>
                <TableCell className="pl-4">
                  <div className="flex items-center gap-3">
                    <Initials name={u.full_name} role={u.role} />
                    <div className="grid min-w-0">
                      <span className="truncate font-medium">{u.full_name}{u.id === me?.id && <span className="ml-1 text-xs font-normal text-muted-foreground">(bạn)</span>}</span>
                      <span className="truncate text-xs text-muted-foreground">{u.email}</span>
                    </div>
                  </div>
                </TableCell>
                <TableCell><Badge className={ROLE_STYLE[u.role]}>{ROLE_LABEL[u.role]}</Badge></TableCell>
                <TableCell className="text-muted-foreground">{new Date(u.created_at).toLocaleDateString("vi-VN")}</TableCell>
                <TableCell>
                  <span className={cn("inline-flex items-center gap-1.5 text-sm", u.is_active ? "text-emerald-700" : "text-rose-700")}>
                    <span className={cn("size-2 rounded-full", u.is_active ? "bg-emerald-500" : "bg-rose-500")} />{u.is_active ? "Hoạt động" : "Đã khóa"}
                  </span>
                </TableCell>
                <TableCell className="pr-4 text-right">
                  {u.id !== me?.id && !deleted(u) && (
                    <div className="flex justify-end gap-1">
                      {u.is_active && (
                        <Button size="sm" variant="ghost" title="Cấp mật khẩu tạm khi người dùng quên mật khẩu" disabled={reset.isPending}
                          onClick={() => reset.mutate(u)}><KeyRound />Mật khẩu tạm</Button>
                      )}
                      <Button size="sm" variant={u.is_active ? "outline" : "default"} disabled={toggle.isPending}
                        className={cn(u.is_active && "text-rose-700 hover:bg-rose-50 hover:text-rose-800")}
                        onClick={() => toggle.mutate({ id: u.id, active: !u.is_active })}>
                        {u.is_active ? "Khóa" : "Mở khóa"}
                      </Button>
                      {u.role !== "admin" && (
                        <ConfirmButton title={`Xóa tài khoản ${u.full_name}?`} confirmLabel="Xóa tài khoản" busy={remove.isPending}
                          onConfirm={() => remove.mutate(u.id)}
                          trigger={<Button size="icon-sm" variant="ghost" aria-label="Xóa tài khoản" className="text-muted-foreground hover:text-rose-700"><Trash2 /></Button>}
                          description={u.role === "candidate"
                            ? "Chỉ làm khi người dùng yêu cầu. Xóa hẳn tài khoản cùng CV (cả file gốc), hồ sơ ứng tuyển, lời mời, hội thoại trợ lý và thông báo. Không hoàn tác được."
                            : "Chỉ làm khi người dùng yêu cầu. Xóa họ tên, email, số điện thoại và khóa đăng nhập; tin tuyển dụng và lịch sử tuyển dụng của công ty được giữ lại. Không hoàn tác được."} />
                      )}
                    </div>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        {users.isLoading && <Loading />}
        <Dialog open={!!temp} onOpenChange={(o) => !o && setTemp(null)}>
          <DialogContent>
            <DialogHeader><DialogTitle>Mật khẩu tạm cho {temp?.name}</DialogTitle></DialogHeader>
            <p className="text-sm text-muted-foreground">Gửi mật khẩu này cho <b className="text-foreground">{temp?.email}</b> qua kênh riêng.
              Mọi phiên đăng nhập cũ đã mất hiệu lực; người dùng nên đổi mật khẩu ngay ở trang Hồ sơ cá nhân. Mật khẩu chỉ hiện một lần.</p>
            <div className="flex items-center gap-2">
              <code data-testid="temp-password" className="flex-1 rounded-md border bg-muted/50 px-3 py-2 font-mono text-base">{temp?.pw}</code>
              <Button variant="outline" onClick={() => navigator.clipboard?.writeText(temp?.pw ?? "").then(() => toast("Đã sao chép"))}><Copy />Sao chép</Button>
            </div>
          </DialogContent>
        </Dialog>
        {users.isSuccess && list.length === 0 && <p className="p-6 text-center text-sm text-muted-foreground">Không có tài khoản phù hợp.</p>}
        {list.length > 0 && (
          <div className="flex items-center justify-between gap-2 border-t px-4 py-3 text-sm text-muted-foreground">
            <span>{nf(list.length)} tài khoản</span>
            <div className="flex items-center gap-2">
              <Button variant="outline" size="sm" disabled={cur <= 1} onClick={() => setPage(cur - 1)}>Trước</Button>
              <span className="tabular-nums">Trang {cur}/{pages}</span>
              <Button variant="outline" size="sm" disabled={cur >= pages} onClick={() => setPage(cur + 1)}>Sau</Button>
            </div>
          </div>
        )}
      </Card>
    </>
  )
}

// Nguồn việc làm ngoài: lịch đồng bộ, từ khóa tự tìm (tổng hợp từ CV), số tin, lượt gần nhất, đồng bộ ngay
function SourcesCard() {
  const qc = useQueryClient()
  const s = useQuery({ queryKey: ["sources"], queryFn: api.sources, refetchInterval: (q) => (q.state.data?.running ? 5000 : false) })
  const sync = useMutation({
    mutationFn: api.syncSources,
    onSuccess: () => { toast("Đang đồng bộ — kết quả hiện ở bảng dưới khi xong"); qc.invalidateQueries({ queryKey: ["sources"] }) },
    onError: (e) => toast.error(e.message),
  })
  const d = s.data
  if (!d) return null
  const hours = d.hours.split(",").map((h) => `${h.trim()}:00`).join(", ")
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><Globe className="size-5 text-primary" />Việc làm từ trang khác</CardTitle>
        <CardDescription>
          Lấy tin qua API công khai của các trang việc làm, {d.enabled ? <>tự đồng bộ mỗi ngày lúc <b>{hours}</b></> : <>đồng bộ theo lịch đang <b>tắt</b> (EXTERNAL_SYNC)</>}.
          Ngoài lượt chung, hệ thống tự tìm thêm theo kỹ năng, nhóm ngành có trong CV của nhiều ứng viên. Mức phù hợp do thuật toán của hệ thống tính; ứng viên ứng tuyển trên trang gốc.
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="text-muted-foreground">Từ khóa tự tìm:</span>
          {d.queries.length ? d.queries.map((q) => <Badge key={q} variant="secondary">{q}</Badge>)
            : <span className="text-muted-foreground">chưa có (cần kỹ năng xuất hiện ở CV của từ 2 ứng viên)</span>}
          <Button size="sm" className="ml-auto" disabled={d.running || sync.isPending} onClick={() => sync.mutate()}>
            {d.running ? <><LoaderCircle className="animate-spin" />Đang đồng bộ…</> : <><RefreshCw />Đồng bộ ngay</>}
          </Button>
        </div>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {d.sources.map((x) => (
            <div key={x.source} className="grid gap-1 rounded-xl border p-3 text-sm">
              <a href={x.url} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1 font-medium hover:text-primary">{x.name}<ExternalLink className="size-3" /></a>
              <span><b className="tabular-nums">{nf(x.open)}</b> <span className="text-muted-foreground">tin đang mở · {nf(x.total)} đã lấy</span></span>
              {x.last ? (
                <span className={cn("text-xs", x.last.error ? "text-destructive" : "text-muted-foreground")}>
                  {timeAgo(x.last.started_at)} · {x.last.error ? `lỗi: ${x.last.error.slice(0, 80)}` : `${x.last.fetched} tin, ${x.last.created} mới, ${x.last.closed} đóng`}
                </span>
              ) : <span className="text-xs text-muted-foreground">Chưa đồng bộ</span>}
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}

export function AdminJobs() {
  const qc = useQueryClient()
  const [q, setQ] = useState("")
  const [state, setState] = useState("all")
  const [source, setSource] = useState("")
  const [page, setPage] = useState(1)
  const jobs = useQuery({ queryKey: ["admin-jobs", q, state, source, page], queryFn: () => api.adminJobs({ q, state, source, page }) })
  const stats = useQuery({ queryKey: ["stats", 30], queryFn: () => api.stats(30) })
  const toggle = useMutation({
    mutationFn: ({ id, open }: { id: number; open: boolean }) => api.setJobOpen(id, open),
    onSuccess: (j) => { toast(j.is_open ? "Đã mở lại tin" : "Đã ẩn tin"); qc.invalidateQueries({ queryKey: ["admin-jobs"] }) },
  })
  const pages = Math.max(1, Math.ceil((jobs.data?.total ?? 0) / 20))
  const st = stats.data
  return (
    <>
      <PageHeader icon={BriefcaseBusiness} title="Tin tuyển dụng" description="Ẩn tin vi phạm hoặc hết hạn (không xóa để giữ lịch sử ứng tuyển)." />
      <div className="grid grid-cols-2 gap-3 md:gap-4 lg:grid-cols-4">
        <StatCard icon={Database} label="Tổng số tin" value={nf(st?.jobs_total)} />
        <StatCard icon={BriefcaseBusiness} label="Đang mở" value={nf(st?.jobs_open)} tone="green" />
        <StatCard icon={Layers} label="Từ VietJobs" value={nf(st?.jobs_by_source.vietjobs)} tone="violet" />
        <StatCard icon={Building2} label="Do NTD đăng" value={nf(st?.jobs_by_source.user)} tone="amber" />
      </div>
      <SourcesCard />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          <Chips value={state} onChange={(v) => { setState(v); setPage(1) }}
            items={[{ key: "all", label: "Tất cả" }, { key: "open", label: "Đang mở" }, { key: "closed", label: "Đã ẩn/đóng" }]} />
          <span className="mx-1 hidden w-px bg-border sm:block" />
          <Chips value={source} onChange={(v) => { setSource(v); setPage(1) }}
            items={[{ key: "", label: "Mọi nguồn" }, { key: "user", label: "Nhà tuyển dụng" }, { key: "vietjobs", label: "VietJobs" },
              { key: "external", label: "Trang việc làm khác" }]} />
        </div>
        <div className="relative w-full sm:w-72">
          <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input className="pl-9" placeholder="Tìm theo chức danh, địa điểm…" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} />
        </div>
      </div>
      <Card className="gap-0 py-0">
        <Table>
          <TableHeader>
            <TableRow><TableHead className="pl-4">Tin</TableHead><TableHead>Công ty / nguồn</TableHead><TableHead>Lương</TableHead><TableHead>Trạng thái</TableHead><TableHead /></TableRow>
          </TableHeader>
          <TableBody>
            {jobs.data?.items.map((j) => {
              const Icon = categoryIcon(j.category)
              return (
                <TableRow key={j.id} className={cn(!j.is_open && "opacity-70")}>
                  <TableCell className="max-w-96 pl-4">
                    <div className="flex items-center gap-3">
                      <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary"><Icon className="size-4" /></span>
                      <div className="grid min-w-0">
                        <span className="truncate font-medium">{j.title}</span>
                        <span className="truncate text-xs text-muted-foreground">{categoryName(j.category)} · {j.location ? titleCase(j.location) : "—"}</span>
                      </div>
                    </div>
                  </TableCell>
                  <TableCell>
                    {j.external_url
                      ? <a href={j.external_url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-violet-700 hover:underline">
                          {SOURCE_LABEL[j.source] ?? j.source}<ExternalLink className="size-3" /></a>
                      : j.company_name ?? <Badge variant="secondary">VietJobs</Badge>}
                  </TableCell>
                  <TableCell className="text-muted-foreground">{j.pay_text ?? salary(j.salary_min, j.salary_max)}</TableCell>
                  <TableCell>{j.is_open ? <Badge className="bg-emerald-50 text-emerald-700">Đang mở</Badge> : <Badge variant="secondary">Đã ẩn</Badge>}</TableCell>
                  <TableCell className="pr-4 text-right">
                    <Button size="sm" variant="outline" onClick={() => toggle.mutate({ id: j.id, open: !j.is_open })}>{j.is_open ? "Ẩn tin" : "Mở lại"}</Button>
                  </TableCell>
                </TableRow>
              )
            })}
          </TableBody>
        </Table>
        {jobs.isLoading && <Loading />}
        {jobs.isSuccess && jobs.data.items.length === 0 && <p className="p-6 text-center text-sm text-muted-foreground">Không có tin phù hợp.</p>}
        <div className="flex items-center justify-between gap-2 border-t px-4 py-3 text-sm text-muted-foreground">
          <span>{nf(jobs.data?.total)} tin</span>
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Trước</Button>
            <span className="tabular-nums">Trang {page}/{nf(pages)}</span>
            <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Sau</Button>
          </div>
        </div>
      </Card>
    </>
  )
}

export function AdminCategories() {
  const qc = useQueryClient()
  const cats = useQuery({ queryKey: ["categories"], queryFn: api.categories })
  const stats = useQuery({ queryKey: ["stats", 30], queryFn: () => api.stats(30) })
  const [editing, setEditing] = useState<Category | "new" | null>(null)
  const del = useMutation({
    mutationFn: api.deleteCategory,
    onSuccess: () => { toast("Đã xóa nhóm ngành"); qc.invalidateQueries({ queryKey: ["categories"] }) },
    onError: (e) => toast.error(e.message),
  })
  const count = (slug: string) => stats.data?.jobs_by_category[slug] ?? 0
  const total = sum(stats.data?.jobs_by_category)
  const list = [...(cats.data ?? [])].sort((a, b) => count(b.slug) - count(a.slug))
  return (
    <>
      <PageHeader icon={Tags} title="Nhóm ngành" description="Danh mục dùng cho tin tuyển dụng và gợi ý nhóm ngành (kNN). Không xóa được nhóm đang có tin."
        actions={<Button onClick={() => setEditing("new")}><Plus />Thêm nhóm ngành</Button>} />
      {cats.isLoading ? <Loading /> : cats.data?.length === 0 ? <EmptyState title="Chưa có nhóm ngành" /> : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {list.map((c) => {
            const Icon = categoryIcon(c.slug), n = count(c.slug)
            return (
              <Card key={c.slug} className="transition-shadow hover:shadow-md">
                <CardContent className="grid gap-3">
                  <div className="flex items-start gap-3">
                    <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-primary/10 text-primary"><Icon className="size-5" /></span>
                    <div className="grid min-w-0 flex-1">
                      <span className="line-clamp-2 font-medium leading-snug">{c.name}</span>
                      <span className="truncate font-mono text-[11px] text-muted-foreground">{c.slug}</span>
                    </div>
                  </div>
                  <div className="grid gap-1">
                    <div className="flex justify-between text-sm"><span className="tabular-nums"><b>{nf(n)}</b> tin</span>
                      <span className="text-muted-foreground">{total ? `${((n / total) * 100).toFixed(1)}%` : "—"}</span></div>
                    <Bar value={n} max={Math.max(...list.map((x) => count(x.slug)), 1)} />
                  </div>
                  <div className="flex justify-end gap-1">
                    <Button size="sm" variant="outline" onClick={() => setEditing(c)}><Pencil />Sửa</Button>
                    <Button size="sm" variant="ghost" className="text-destructive" disabled={n > 0} title={n > 0 ? "Nhóm đang có tin, không xóa được" : "Xóa nhóm ngành"}
                      onClick={() => confirm(`Xóa nhóm ngành “${c.name}”?`) && del.mutate(c.slug)}><Trash2 /></Button>
                  </div>
                </CardContent>
              </Card>
            )
          })}
        </div>
      )}
      <CategoryForm cat={editing} onClose={() => setEditing(null)} />
    </>
  )
}

function CategoryForm({ cat, onClose }: { cat: Category | "new" | null; onClose: () => void }) {
  const qc = useQueryClient()
  const isNew = cat === "new"
  const save = useMutation({
    mutationFn: api.saveCategory,
    onSuccess: () => { toast.success("Đã lưu nhóm ngành"); qc.invalidateQueries({ queryKey: ["categories"] }); onClose() },
    onError: (e) => toast.error(e.message),
  })
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    const name = String(f.get("name")).trim()
    // mã sinh từ tên (giữ dấu tiếng Việt như danh mục VietJobs), chỉ khi thêm mới
    const slug = isNew ? name.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "_").replace(/^_|_$/g, "") : (cat as Category).slug
    save.mutate({ slug, name })
  }
  return (
    <Dialog open={!!cat} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>{isNew ? "Thêm nhóm ngành" : "Sửa nhóm ngành"}</DialogTitle></DialogHeader>
        <form onSubmit={submit} className="grid gap-3">
          <div className="grid gap-1.5"><Label htmlFor="cat-name">Tên hiển thị</Label>
            <Input id="cat-name" name="name" required defaultValue={isNew ? "" : (cat as Category | null)?.name} /></div>
          <Button type="submit" disabled={save.isPending}>Lưu</Button>
        </form>
      </DialogContent>
    </Dialog>
  )
}
