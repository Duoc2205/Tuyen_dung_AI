import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { BriefcaseBusiness, FileText, Pencil, Plus, Search, Send, Trash2, Users } from "lucide-react"
import { useState, type FormEvent } from "react"
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts"
import { toast } from "sonner"

import { EmptyState, Loading, PageHeader, StatCard } from "@/components/common"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { api, type Category, type Role } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { PARSE_LABEL, ROLE_LABEL, STATUS_LABEL, categoryName, pct, salary } from "@/lib/labels"

const COLORS = ["var(--color-chart-1)", "var(--color-chart-2)", "var(--color-chart-3)", "var(--color-chart-4)", "var(--color-chart-5)", "#94a3b8"]
const rows = (d?: Record<string, number>, labels?: Record<string, string>) =>
  Object.entries(d ?? {}).map(([k, v]) => ({ name: labels?.[k] ?? (k === "None" ? "Khác" : k), value: v }))

function PieCard({ title, data }: { title: string; data: { name: string; value: number }[] }) {
  return (
    <Card>
      <CardHeader><CardTitle className="text-base">{title}</CardTitle></CardHeader>
      <CardContent className="h-64">
        {data.length === 0 ? <p className="text-sm text-muted-foreground">Chưa có dữ liệu</p> : (
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie data={data} dataKey="value" nameKey="name" innerRadius={50} outerRadius={80} paddingAngle={2}>
                {data.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
              </Pie>
              <Tooltip />
              <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
            </PieChart>
          </ResponsiveContainer>
        )}
      </CardContent>
    </Card>
  )
}

export function AdminDashboard() {
  const [days, setDays] = useState(30)
  const s = useQuery({ queryKey: ["stats", days], queryFn: () => api.stats(days) })
  const d = s.data
  const sum = (o?: Record<string, number>) => Object.values(o ?? {}).reduce((a, b) => a + b, 0)
  const cats = Object.entries(d?.jobs_by_category ?? {}).filter(([k]) => k !== "None")
    .map(([k, v]) => ({ name: categoryName(k), value: v })).sort((a, b) => b.value - a.value).slice(0, 10)
  const timeline = d?.timeline.map((t) => ({ ...t, label: t.date.slice(5).split("-").reverse().join("/") }))
  return (
    <>
      <PageHeader title="Thống kê hệ thống" description="Tổng quan người dùng, tin tuyển dụng, CV và hồ sơ ứng tuyển." />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard icon={Users} label="Người dùng" value={sum(d?.users_by_role)} hint={`${d?.users_by_role.candidate ?? 0} ứng viên · ${d?.users_by_role.recruiter ?? 0} NTD`} />
        <StatCard icon={BriefcaseBusiness} label="Tin đang mở" value={(d?.jobs_open ?? 0).toLocaleString("vi-VN")} hint={`${(d?.jobs_total ?? 0).toLocaleString("vi-VN")} tin tổng cộng`} tone="green" />
        <StatCard icon={FileText} label="CV đã tải" value={sum(d?.cvs_by_status)} hint={`${d?.cvs_by_status.done ?? 0} đã phân tích`} tone="violet" />
        <StatCard icon={Send} label="Hồ sơ ứng tuyển" value={sum(d?.applications_by_status)} hint={`điểm phù hợp TB ${d?.avg_score != null ? pct(d.avg_score) : "—"}`} tone="amber" />
      </div>
      <Card>
        <CardHeader className="flex items-center justify-between">
          <div><CardTitle>Hoạt động theo ngày</CardTitle><CardDescription>Đăng ký mới, CV tải lên, hồ sơ ứng tuyển</CardDescription></div>
          <Select items={{ "7": "7 ngày qua", "30": "30 ngày qua", "90": "90 ngày qua" }} value={String(days)} onValueChange={(v) => v && setDays(Number(v))}>
            <SelectTrigger className="w-36"><SelectValue /></SelectTrigger>
            <SelectContent>{[7, 30, 90].map((x) => <SelectItem key={x} value={String(x)}>{x} ngày qua</SelectItem>)}</SelectContent>
          </Select>
        </CardHeader>
        <CardContent className="h-72">
          {s.isLoading ? <Loading /> : (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={timeline}>
                <CartesianGrid vertical={false} strokeOpacity={0.3} />
                <XAxis dataKey="label" fontSize={12} minTickGap={16} />
                <YAxis allowDecimals={false} fontSize={12} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area type="monotone" dataKey="users" name="Đăng ký" stroke="var(--color-chart-1)" fill="var(--color-chart-1)" fillOpacity={0.15} />
                <Area type="monotone" dataKey="cvs" name="CV" stroke="var(--color-chart-2)" fill="var(--color-chart-2)" fillOpacity={0.15} />
                <Area type="monotone" dataKey="applications" name="Ứng tuyển" stroke="var(--color-chart-4)" fill="var(--color-chart-4)" fillOpacity={0.15} />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </CardContent>
      </Card>
      <div className="grid gap-6 lg:grid-cols-3">
        <PieCard title="Người dùng theo vai trò" data={rows(d?.users_by_role, ROLE_LABEL)} />
        <PieCard title="Hồ sơ theo trạng thái" data={rows(d?.applications_by_status, STATUS_LABEL)} />
        <PieCard title="CV theo cách trích xuất" data={rows(d?.cvs_by_method, { llm: "AI (LLM + trích dẫn)", rule: "Bộ quy tắc" })} />
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader><CardTitle className="text-base">Tin tuyển dụng theo nhóm ngành (top 10)</CardTitle></CardHeader>
          <CardContent className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={cats} layout="vertical" margin={{ left: 10 }}>
                <CartesianGrid horizontal={false} strokeOpacity={0.3} />
                <XAxis type="number" allowDecimals={false} fontSize={12} />
                <YAxis type="category" dataKey="name" width={200} fontSize={11} tickFormatter={(v: string) => (v.length > 26 ? v.slice(0, 25) + "…" : v)} />
                <Tooltip />
                <Bar dataKey="value" name="Số tin" fill="var(--color-chart-1)" radius={4} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
        <PieCard title="CV theo trạng thái phân tích" data={rows(d?.cvs_by_status, PARSE_LABEL)} />
      </div>
    </>
  )
}

export function AdminUsers() {
  const qc = useQueryClient()
  const { user: me } = useAuth()
  const [q, setQ] = useState("")
  const [role, setRole] = useState<Role | "all">("all")
  const [page, setPage] = useState(1)
  const users = useQuery({ queryKey: ["users"], queryFn: api.users })
  const toggle = useMutation({
    mutationFn: ({ id, active }: { id: number; active: boolean }) => api.setUserActive(id, active),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["users"] }),
    onError: (e) => toast.error(e.message),
  })
  const list = users.data?.filter((u) => (role === "all" || u.role === role)
    && (!q || `${u.full_name} ${u.email}`.toLowerCase().includes(q.toLowerCase()))) ?? []
  const PER = 20
  const pages = Math.max(1, Math.ceil(list.length / PER))
  const cur = Math.min(page, pages)
  return (
    <>
      <PageHeader title="Người dùng" description="Khóa tài khoản vi phạm; tài khoản bị khóa không đăng nhập được và phiên cũ mất hiệu lực." />
      <Card className="gap-0 py-0">
        <div className="flex flex-wrap gap-2 border-b p-3">
          <div className="relative min-w-60 flex-1">
            <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input className="pl-9" placeholder="Tìm theo họ tên, email…" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} />
          </div>
          <Select items={{ all: "Tất cả vai trò", ...ROLE_LABEL }} value={role} onValueChange={(v) => { setRole((v ?? "all") as Role | "all"); setPage(1) }}>
            <SelectTrigger className="w-44"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="all">Tất cả vai trò</SelectItem>
              {Object.entries(ROLE_LABEL).map(([k, l]) => <SelectItem key={k} value={k}>{l}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>
        <Table>
          <TableHeader>
            <TableRow><TableHead className="pl-4">Họ tên</TableHead><TableHead>Email</TableHead><TableHead>Vai trò</TableHead><TableHead>Ngày tạo</TableHead><TableHead>Trạng thái</TableHead><TableHead /></TableRow>
          </TableHeader>
          <TableBody>
            {list.slice((cur - 1) * PER, cur * PER).map((u) => (
              <TableRow key={u.id}>
                <TableCell className="pl-4 font-medium">{u.full_name}</TableCell>
                <TableCell>{u.email}</TableCell>
                <TableCell>{ROLE_LABEL[u.role]}</TableCell>
                <TableCell className="text-muted-foreground">{new Date(u.created_at).toLocaleDateString("vi-VN")}</TableCell>
                <TableCell><Badge variant={u.is_active ? "default" : "destructive"}>{u.is_active ? "Hoạt động" : "Đã khóa"}</Badge></TableCell>
                <TableCell className="pr-4 text-right">
                  {u.id !== me?.id && (
                    <Button size="sm" variant="outline" onClick={() => toggle.mutate({ id: u.id, active: !u.is_active })}>
                      {u.is_active ? "Khóa" : "Mở khóa"}
                    </Button>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        {users.isSuccess && list.length === 0 && <p className="p-6 text-center text-sm text-muted-foreground">Không có người dùng phù hợp.</p>}
        {list.length > 0 && (
          <div className="flex items-center justify-between gap-2 border-t px-4 py-3 text-sm text-muted-foreground">
            <span>{list.length} người dùng</span>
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

export function AdminJobs() {
  const qc = useQueryClient()
  const [q, setQ] = useState("")
  const [state, setState] = useState("all")
  const [page, setPage] = useState(1)
  const jobs = useQuery({ queryKey: ["admin-jobs", q, state, page], queryFn: () => api.adminJobs({ q, state, page }) })
  const toggle = useMutation({
    mutationFn: ({ id, open }: { id: number; open: boolean }) => api.setJobOpen(id, open),
    onSuccess: (j) => { toast(j.is_open ? "Đã mở lại tin" : "Đã ẩn tin"); qc.invalidateQueries({ queryKey: ["admin-jobs"] }) },
  })
  const pages = Math.max(1, Math.ceil((jobs.data?.total ?? 0) / 20))
  return (
    <>
      <PageHeader title="Tin tuyển dụng" description={`${(jobs.data?.total ?? 0).toLocaleString("vi-VN")} tin · ẩn tin vi phạm hoặc hết hạn (không xóa để giữ lịch sử ứng tuyển).`} />
      <Card className="gap-0 py-0">
        <div className="flex flex-wrap gap-2 border-b p-3">
          <div className="relative min-w-60 flex-1">
            <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input className="pl-9" placeholder="Tìm theo chức danh, địa điểm…" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} />
          </div>
          <Select items={{ all: "Tất cả", open: "Đang mở", closed: "Đã ẩn/đóng" }} value={state} onValueChange={(v) => { setState(v ?? "all"); setPage(1) }}>
            <SelectTrigger className="w-40"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="all">Tất cả</SelectItem><SelectItem value="open">Đang mở</SelectItem><SelectItem value="closed">Đã ẩn/đóng</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <Table>
          <TableHeader>
            <TableRow><TableHead className="pl-4">Tin</TableHead><TableHead>Công ty / nguồn</TableHead><TableHead>Lương</TableHead><TableHead>Trạng thái</TableHead><TableHead /></TableRow>
          </TableHeader>
          <TableBody>
            {jobs.data?.items.map((j) => (
              <TableRow key={j.id}>
                <TableCell className="max-w-80 pl-4">
                  <div className="truncate font-medium">{j.title}</div>
                  <div className="truncate text-xs text-muted-foreground">{categoryName(j.category)} · {j.location || "—"}</div>
                </TableCell>
                <TableCell>{j.company_name ?? <span className="text-muted-foreground">VietJobs (dữ liệu mẫu)</span>}</TableCell>
                <TableCell className="text-muted-foreground">{salary(j.salary_min, j.salary_max)}</TableCell>
                <TableCell>{j.is_open ? <Badge className="bg-emerald-50 text-emerald-700">Đang mở</Badge> : <Badge variant="secondary">Đã ẩn</Badge>}</TableCell>
                <TableCell className="pr-4 text-right">
                  <Button size="sm" variant="outline" onClick={() => toggle.mutate({ id: j.id, open: !j.is_open })}>{j.is_open ? "Ẩn tin" : "Mở lại"}</Button>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        {jobs.isLoading && <Loading />}
        <div className="flex items-center justify-center gap-2 border-t p-3">
          <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Trước</Button>
          <span className="text-sm tabular-nums">Trang {page}/{pages}</span>
          <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Sau</Button>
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
  return (
    <>
      <PageHeader title="Nhóm ngành" description="Danh mục dùng cho tin tuyển dụng và gợi ý nhóm ngành (kNN). Không xóa được nhóm đang có tin."
        actions={<Button onClick={() => setEditing("new")}><Plus />Thêm nhóm ngành</Button>} />
      {cats.isLoading ? <Loading /> : cats.data?.length === 0 ? <EmptyState title="Chưa có nhóm ngành" /> : (
        <Card className="py-0">
          <Table>
            <TableHeader><TableRow><TableHead className="pl-4">Tên hiển thị</TableHead><TableHead>Mã</TableHead><TableHead>Số tin</TableHead><TableHead /></TableRow></TableHeader>
            <TableBody>
              {cats.data?.map((c) => (
                <TableRow key={c.slug}>
                  <TableCell className="pl-4 font-medium">{c.name}</TableCell>
                  <TableCell className="max-w-64 truncate font-mono text-xs text-muted-foreground">{c.slug}</TableCell>
                  <TableCell className="tabular-nums">{(stats.data?.jobs_by_category[c.slug] ?? 0).toLocaleString("vi-VN")}</TableCell>
                  <TableCell className="pr-4">
                    <div className="flex justify-end gap-1">
                      <Button size="sm" variant="outline" onClick={() => setEditing(c)}><Pencil />Sửa</Button>
                      <Button size="sm" variant="ghost" className="text-destructive" onClick={() => confirm(`Xóa nhóm ngành “${c.name}”?`) && del.mutate(c.slug)}><Trash2 /></Button>
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Card>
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
