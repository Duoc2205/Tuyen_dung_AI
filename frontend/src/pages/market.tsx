// Thị trường việc làm (công khai): lương theo kinh nghiệm/nhóm ngành, kỹ năng và địa điểm tuyển nhiều, yêu cầu kinh nghiệm/học vấn.
// Thống kê mô tả trên tin đang mở; ứng viên đăng nhập thấy thêm kỹ năng nào trong CV của mình đang được tuyển nhiều.
import { useQuery } from "@tanstack/react-query"
import { BriefcaseBusiness, Check, ChartColumnBig, GraduationCap, MapPin, Wallet, Wrench } from "lucide-react"
import { Link, useSearchParams } from "react-router-dom"
import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"

import { Loading, StatCard, categoryIcon } from "@/components/common"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { api, type Quant } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { EDU_LABEL, categoryName, titleCase } from "@/lib/labels"
import { cn } from "@/lib/utils"

const tr = (x: number | null | undefined) => (x == null ? "—" : `${x.toLocaleString("vi-VN")} tr`)
const share = (x: number, n: number) => (n ? `${Math.round((x / n) * 100)}%` : "0%")

export function MarketPage() {
  const [sp, setSp] = useSearchParams()
  const category = sp.get("category")
  const { user } = useAuth()
  const overview = useQuery({ queryKey: ["overview"], queryFn: api.overview })
  const m = useQuery({ queryKey: ["market", category], queryFn: () => api.market(category) })
  const cvs = useQuery({ queryKey: ["cvs"], queryFn: api.myCVs, enabled: user?.role === "candidate" })
  const mine = new Set((cvs.data?.find((c) => c.parse_status === "done")?.parsed?.technical_skills ?? []).map((s) => s.toLowerCase()))
  const pick = (c: string | null) => setSp(c ? { category: c } : {}, { replace: true })
  const d = m.data

  return (
    <div className={cn("grid gap-6", !user && "mx-auto max-w-6xl px-4 py-8")}>
      <section className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-slate-900 via-indigo-900 to-primary p-6 text-white md:p-8">
        <div className="absolute -right-16 -top-16 size-56 rounded-full bg-white/10" aria-hidden />
        <div className="relative grid gap-2">
          <h1 className="flex items-center gap-2 text-2xl font-bold tracking-tight md:text-3xl"><ChartColumnBig className="size-7" />Thị trường việc làm</h1>
          <p className="max-w-3xl text-white/80">
            Mức lương, kỹ năng và địa điểm được tuyển nhiều, tính từ {d ? d.jobs.toLocaleString("vi-VN") : "…"} tin đang mở
            {category ? <> trong nhóm <b className="text-white">{categoryName(category)}</b></> : " (VietJobs và nhà tuyển dụng trên hệ thống)"}.
          </p>
        </div>
      </section>

      {/* lọc nhóm ngành: một hàng phía trên các biểu đồ */}
      <div className="flex gap-2 overflow-x-auto pb-1" role="tablist" aria-label="Lọc theo nhóm ngành">
        {[null, ...(overview.data?.by_category.map((c) => c.category) ?? [])].map((c) => {
          const Icon = c ? categoryIcon(c) : BriefcaseBusiness
          return (
            <button key={c ?? "all"} type="button" role="tab" aria-selected={category === c} onClick={() => pick(c)}
              className={cn("flex shrink-0 items-center gap-1.5 rounded-full border px-3 py-1 text-sm transition-colors",
                category === c ? "border-primary bg-primary text-primary-foreground" : "bg-background hover:border-primary/50")}>
              <Icon className="size-3.5" />{c ? categoryName(c) : "Tất cả nhóm ngành"}
            </button>
          )
        })}
      </div>

      {m.isLoading || !d ? <Loading /> : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard icon={BriefcaseBusiness} label="Tin đang mở" value={d.jobs.toLocaleString("vi-VN")} />
            <StatCard icon={Wallet} tone="green" label="Lương trung vị / tháng" value={tr(d.salary.median)} hint={`${share(d.with_salary, d.jobs)} tin có ghi lương`} />
            <StatCard icon={Wallet} tone="violet" label="Khoảng phổ biến (25–75%)" value={d.salary.p25 == null ? "—" : `${d.salary.p25.toLocaleString("vi-VN")}–${tr(d.salary.p75)}`} />
            <StatCard icon={Wrench} tone="amber" label="Kỹ năng được nhắc nhiều nhất" value={d.top_skills[0]?.skill ?? "—"}
              hint={d.top_skills[0] ? `${Math.round(d.top_skills[0].share * 100)}% số tin` : undefined} />
          </div>

          <div className="grid gap-6 xl:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Lương theo kinh nghiệm yêu cầu</CardTitle>
                <CardDescription>Trung vị (triệu/tháng) của tin có ghi lương; rê chuột để xem khoảng 25–75% và số tin</CardDescription>
              </CardHeader>
              <CardContent className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={d.salary_by_experience} margin={{ top: 24, right: 8, left: -12, bottom: 0 }}>
                    <CartesianGrid vertical={false} stroke="var(--border)" />
                    <XAxis dataKey="band" tickLine={false} axisLine={false} fontSize={12} />
                    <YAxis tickLine={false} axisLine={false} fontSize={12} />
                    <Tooltip cursor={{ fill: "var(--muted)" }} content={<QuantTip />} />
                    <Bar dataKey="median" fill="var(--primary)" radius={[4, 4, 0, 0]} maxBarSize={56}>
                      <LabelList dataKey="median" position="top" fontSize={12} formatter={(v) => (v == null ? "" : tr(Number(v)))} />
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2"><Wrench className="size-5 text-primary" />Kỹ năng được yêu cầu nhiều nhất</CardTitle>
                <CardDescription>
                  Tỷ lệ tin có ghi kỹ năng{mine.size > 0 && <> · <Check className="inline size-3.5 text-emerald-600" /> = CV của bạn đã có</>}
                </CardDescription>
              </CardHeader>
              <CardContent className="grid gap-2">
                {d.top_skills.slice(0, 12).map((s) => (
                  <HBar key={s.skill} label={s.skill} value={s.share} max={d.top_skills[0].share} text={`${Math.round(s.share * 100)}%`}
                    mark={mine.has(s.skill)} to={`/jobs?q=${encodeURIComponent(s.skill)}`} />
                ))}
              </CardContent>
            </Card>
          </div>

          {!category && d.salary_by_category.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Lương theo nhóm ngành</CardTitle>
                <CardDescription>Thanh = khoảng 25–75% · vạch đậm = trung vị (triệu/tháng); bấm một nhóm để xem chi tiết. Chỉ nhóm có từ 20 tin ghi lương.</CardDescription>
              </CardHeader>
              <CardContent><RangeList rows={d.salary_by_category} onPick={pick} /></CardContent>
            </Card>
          )}

          <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
            <Card>
              <CardHeader><CardTitle className="flex items-center gap-2"><MapPin className="size-5 text-primary" />Địa điểm tuyển nhiều</CardTitle></CardHeader>
              <CardContent className="grid gap-2">
                {d.top_locations.map((l) => (
                  <HBar key={l.location} label={titleCase(l.location)} value={l.count} max={d.top_locations[0].count} text={l.count.toLocaleString("vi-VN")}
                    to={`/jobs?location=${encodeURIComponent(l.location)}${category ? `&category=${category}` : ""}`} />
                ))}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="flex items-center gap-2"><BriefcaseBusiness className="size-5 text-primary" />Kinh nghiệm yêu cầu</CardTitle></CardHeader>
              <CardContent className="grid gap-2">
                {d.experience.map((e) => (
                  <HBar key={e.band} label={e.band} value={e.count} max={Math.max(...d.experience.map((x) => x.count))} text={share(e.count, d.jobs)} />
                ))}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="flex items-center gap-2"><GraduationCap className="size-5 text-primary" />Học vấn tối thiểu</CardTitle></CardHeader>
              <CardContent className="grid gap-2">
                {d.education.map((e) => (
                  <HBar key={e.level} label={EDU_LABEL[e.level] ?? e.level} value={e.count} max={d.education[0].count} text={share(e.count, d.jobs)} />
                ))}
              </CardContent>
            </Card>
          </div>
          <p className="text-xs text-muted-foreground">
            Thống kê mô tả trên tin đang mở; lương lấy điểm giữa khoảng lương được ghi (bỏ tin “thỏa thuận”). Số liệu làm mới mỗi 5 phút.
          </p>
        </>
      )}
    </div>
  )
}

function QuantTip({ active, payload }: { active?: boolean; payload?: { payload: Quant & { band: string } }[] }) {
  const q = payload?.[0]?.payload
  if (!active || !q) return null
  return (
    <div className="rounded-lg border bg-background px-3 py-2 text-xs shadow-md">
      <p className="font-medium">{q.band}</p>
      <p>Trung vị: <b>{tr(q.median)}</b></p>
      <p>Khoảng 25–75%: {tr(q.p25)} – {tr(q.p75)}</p>
      <p className="text-muted-foreground">{q.n.toLocaleString("vi-VN")} tin có ghi lương</p>
    </div>
  )
}

function HBar({ label, value, max, text, mark, to }: { label: string; value: number; max: number; text: string; mark?: boolean; to?: string }) {
  const inner = (
    <>
      <div className="flex items-center justify-between gap-2 text-sm">
        <span className="flex min-w-0 items-center gap-1.5">
          <span className="truncate">{label}</span>{mark && <Check className="size-3.5 shrink-0 text-emerald-600" aria-label="CV của bạn đã có" />}
        </span>
        <span className="shrink-0 tabular-nums text-muted-foreground">{text}</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-muted">
        <div className="h-full rounded-full bg-primary" style={{ width: `${max ? Math.max(2, (value / max) * 100) : 0}%` }} />
      </div>
    </>
  )
  return to ? <Link to={to} className="grid gap-1 rounded-md hover:bg-muted/50" title={`Xem việc làm: ${label}`}>{inner}</Link> : <div className="grid gap-1">{inner}</div>
}

function RangeList({ rows, onPick }: { rows: (Quant & { category: string })[]; onPick: (c: string) => void }) {
  const hi = Math.max(...rows.map((r) => r.p75 ?? 0))
  const x = (v: number | null) => `${((v ?? 0) / hi) * 100}%`
  return (
    <div className="grid gap-2">
      {rows.map((r) => {
        const Icon = categoryIcon(r.category)
        return (
          <button key={r.category} type="button" onClick={() => onPick(r.category)} title={`${categoryName(r.category)}: ${tr(r.p25)} – ${tr(r.p75)}, trung vị ${tr(r.median)} (${r.n} tin)`}
            className="grid items-center gap-x-3 gap-y-1 rounded-md px-1 py-1 text-left text-sm hover:bg-muted/50 md:grid-cols-[16rem_1fr_6rem]">
            <span className="flex min-w-0 items-center gap-2"><Icon className="size-4 shrink-0 text-muted-foreground" /><span className="truncate">{categoryName(r.category)}</span></span>
            <span className="relative h-3 rounded-full bg-muted">
              <span className="absolute inset-y-0 rounded-full bg-primary/30" style={{ left: x(r.p25), width: `calc(${x(r.p75)} - ${x(r.p25)})` }} />
              <span className="absolute inset-y-[-2px] w-1 -translate-x-1/2 rounded-full bg-primary" style={{ left: x(r.median) }} />
            </span>
            <span className="tabular-nums text-muted-foreground md:text-right"><b className="text-foreground">{tr(r.median)}</b></span>
          </button>
        )
      })}
    </div>
  )
}
