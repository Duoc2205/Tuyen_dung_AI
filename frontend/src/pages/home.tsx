// Trang chủ công khai: tìm kiếm nhanh, số liệu hệ thống, nhóm ngành, thị trường việc làm (lương, địa điểm, kỹ năng),
// việc làm mới / lương cao, tính năng cho từng vai trò, câu hỏi thường gặp. Số liệu lấy từ /api/jobs/overview (tin thật).
import { useQuery } from "@tanstack/react-query"
import {
  ArrowRight, Bell, Bookmark, BriefcaseBusiness, Building2, CalendarClock, ChartColumn, ChevronDown, Factory, FileUp, Flame,
  GraduationCap, HeartPulse, Landmark, Languages, Layers, Leaf, ListChecks, MapPin, Megaphone, MessageCircle, Monitor, Palette,
  Scale, Search, Shapes, ShieldCheck, ShoppingBag, Sparkles, Target, Truck, Users, UtensilsCrossed, Wallet, Zap,
  type LucideIcon,
} from "lucide-react"
import { useState, type FormEvent } from "react"
import { Link, useNavigate } from "react-router-dom"

import { JobCard, ScoreRing } from "@/components/common"
import { Button, buttonVariants } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { api } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { categoryName } from "@/lib/labels"
import { cn } from "@/lib/utils"

const STEPS = [
  { icon: FileUp, title: "Tải CV lên", text: "PDF, Word hoặc ảnh scan. Họ tên, email, số điện thoại… được ẩn danh trước khi phân tích." },
  { icon: Sparkles, title: "AI đọc và trích xuất", text: "Kỹ năng, học vấn, kinh nghiệm — mỗi thông tin kèm câu trích dẫn từ CV để kiểm chứng." },
  { icon: Target, title: "Gợi ý có giải thích", text: "Thuật toán so khớp CV với tin tuyển dụng, nêu rõ kỹ năng khớp và còn thiếu." },
]

// biểu tượng cho 16 nhóm ngành (slug theo VietJobs); nhóm mới do quản trị thêm dùng biểu tượng chung
const CAT_ICON: Record<string, LucideIcon> = {
  "công_nghệ_thông_tin_kỹ_thuật_số": Monitor,
  "du_lịch_nhà_hàng_khách_sạn_dịch_vụ": UtensilsCrossed,
  "giáo_dục_đào_tạo_nghiên_cứu": GraduationCap,
  "kinh_doanh_bán_hàng_chăm_sóc_khách_hàng": ShoppingBag,
  "kỹ_thuật_điện_điện_tử_viễn_thông": Zap,
  "logistics_vận_tải_chuỗi_cung_ứng": Truck,
  "marketing_truyền_thông_quảng_cáo_nội_dung": Megaphone,
  "ngôn_ngữ_dịch_thuật": Languages,
  "nhân_sự_hành_chính_pháp_chế_tư_vấn": Scale,
  "nhóm_nghề_khác": Shapes,
  "nông_nghiệp_năng_lượng_môi_trường": Leaf,
  "sản_xuất_lao_động_phổ_thông_cơ_khí": Factory,
  "tài_chính_kế_toán_ngân_hàng_bảo_hiểm": Landmark,
  "thiết_kế_nghệ_thuật_giải_trí_truyền_hình_báo_chí": Palette,
  "xây_dựng_kiến_trúc_bất_động_sản": Building2,
  "y_tế_dược_chăm_sóc_sức_khỏe_công_nghệ_sinh_học": HeartPulse,
}

const FOR_CANDIDATE = [
  { icon: Target, text: "Gợi ý việc làm xếp theo mức phù hợp, chỉ rõ kỹ năng khớp và còn thiếu" },
  { icon: Layers, text: "Gợi ý nhóm ngành hợp với hồ sơ, so với hàng nghìn tin đã biết" },
  { icon: MessageCircle, text: "Trợ lý hỏi đáp về CV và các việc đã được gợi ý" },
  { icon: Bookmark, text: "Lưu tin, theo dõi hồ sơ ứng tuyển và lịch phỏng vấn" },
  { icon: Bell, text: "Thông báo ngay khi CV phân tích xong hoặc có tin mới phù hợp" },
]
const FOR_RECRUITER = [
  { icon: ListChecks, text: "Ứng viên được xếp hạng sẵn, kèm lý do cho từng điểm số" },
  { icon: ShieldCheck, text: "Hồ sơ ẩn danh — chỉ thấy họ tên, liên hệ khi đã mời phỏng vấn" },
  { icon: CalendarClock, text: "Quản lý quy trình: xem xét, hẹn phỏng vấn, gửi kết quả" },
  { icon: ChartColumn, text: "Thống kê tin đăng, lượt ứng tuyển và lịch phỏng vấn sắp tới" },
  { icon: Sparkles, text: "Tin mới đăng được gửi tới các ứng viên có hồ sơ phù hợp" },
]

const FAQ = [
  ["AI có tự quyết định tuyển hay loại ứng viên không?",
    "Không. AI chỉ đọc CV để trích xuất thông tin (kèm câu trích dẫn) và diễn giải kết quả. Điểm phù hợp do thuật toán tính trên kỹ năng, học vấn, kinh nghiệm và độ tương đồng nội dung; quyết định luôn thuộc về nhà tuyển dụng."],
  ["Thông tin cá nhân trong CV được xử lý thế nào?",
    "Họ tên, email, số điện thoại, địa chỉ, ngày sinh, giới tính, tình trạng hôn nhân… được ẩn danh trước khi phân tích, nên không ảnh hưởng đến điểm số. Bạn có thể tải về hoặc xóa toàn bộ dữ liệu của mình trong trang Hồ sơ."],
  ["Hệ thống đọc được những định dạng CV nào?",
    "PDF, Word (.docx) và ảnh chụp/scan (PNG, JPG — đọc bằng nhận dạng ký tự). CV tiếng Việt hoặc tiếng Anh đều được."],
  ["Điểm phù hợp được tính như thế nào?",
    "Kết hợp mức đáp ứng kỹ năng yêu cầu, trình độ học vấn, số năm kinh nghiệm và độ tương đồng ngữ nghĩa giữa CV với tin tuyển dụng. Mỗi kết quả đều kèm giải thích: kỹ năng nào khớp, kỹ năng nào còn thiếu."],
]

const title = (s: string) => s.replace(/(^|\s)\p{L}/gu, (m) => m.toUpperCase())

export function HomePage() {
  const nav = useNavigate()
  const { user } = useAuth()
  const [q, setQ] = useState("")
  const [allCats, setAllCats] = useState(false)
  const [tab, setTab] = useState<"new" | "salary">("new")
  const ov = useQuery({ queryKey: ["overview"], queryFn: api.overview })
  const jobs = useQuery({ queryKey: ["jobs", "home", tab], queryFn: () => api.jobs({ page: 1, sort: tab }) })
  const search = (e: FormEvent) => { e.preventDefault(); nav(`/jobs?q=${encodeURIComponent(q)}`) }
  const d = ov.data
  const maxCat = Math.max(1, ...(d?.by_category.map((c) => c.count) ?? [1]))
  const maxLoc = Math.max(1, ...(d?.top_locations.map((c) => c.count) ?? [1]))
  const salary = (d?.salary_by_category ?? []).slice(0, 8).map((r) => ({ name: categoryName(r.category), avg: r.avg, count: r.count }))
  const maxSal = Math.max(1, ...salary.map((r) => r.avg))
  const cats = allCats ? d?.by_category : d?.by_category.slice(0, 8)
  const home = user ? { candidate: "/candidate", recruiter: "/recruiter", admin: "/admin" }[user.role] : null

  return (
    <div>
      {/* hero */}
      <section className="border-b bg-gradient-to-b from-blue-50 via-background to-background">
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-16 md:py-20 lg:grid-cols-[1.25fr_1fr]">
        <div className="grid gap-8">
          <div className="grid max-w-3xl gap-4">
            <span className="w-fit rounded-full border bg-background px-3 py-1 text-xs font-medium text-primary">
              Ứng dụng AI phân tích hồ sơ ứng viên
            </span>
            <h1 className="text-4xl font-bold tracking-tight md:text-5xl">
              Tìm đúng việc, tuyển đúng người — <span className="text-primary">nhanh hơn và minh bạch hơn</span>
            </h1>
            <p className="text-lg text-muted-foreground">
              Tải CV để nhận gợi ý việc làm và nhóm ngành phù hợp. Nhà tuyển dụng xem ứng viên đã được xếp hạng kèm lý do cụ thể.
            </p>
          </div>
          <div className="grid max-w-2xl gap-3">
            <form onSubmit={search} className="flex gap-2 rounded-xl border bg-background p-2 shadow-sm">
              <div className="flex flex-1 items-center gap-2 px-2">
                <Search className="size-5 text-muted-foreground" />
                <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Chức danh, kỹ năng… (vd: kế toán, java)"
                  className="border-0 shadow-none focus-visible:ring-0" />
              </div>
              <Button type="submit" size="lg" className="px-6">Tìm việc</Button>
            </form>
            {d && d.top_skills.length > 0 && (
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <span className="flex items-center gap-1 text-muted-foreground"><Flame className="size-4 text-orange-500" />Tìm nhiều:</span>
                {d.top_skills.slice(0, 6).map((s) => (
                  <Link key={s.skill} to={`/jobs?q=${encodeURIComponent(s.skill)}`}
                    className="rounded-full border bg-background px-3 py-0.5 transition-colors hover:border-primary hover:text-primary">{s.skill}</Link>
                ))}
              </div>
            )}
          </div>
          <div className="grid max-w-2xl grid-cols-3 gap-4">
            {[
              { icon: BriefcaseBusiness, v: d?.jobs_open, l: "việc làm đang tuyển" },
              { icon: Layers, v: d?.categories, l: "nhóm ngành" },
              { icon: Users, v: d?.candidates, l: "ứng viên" },
            ].map(({ icon: Icon, v, l }) => (
              <div key={l} className="flex items-center gap-3">
                <span className="grid size-10 place-items-center rounded-lg bg-primary/10 text-primary"><Icon className="size-5" /></span>
                <div className="grid leading-tight">
                  <span className="text-xl font-semibold tabular-nums">{v?.toLocaleString("vi-VN") ?? "—"}</span>
                  <span className="text-xs text-muted-foreground">{l}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
        <HeroIllustration />
        </div>
      </section>

      {/* cách hoạt động */}
      <section className="mx-auto grid max-w-6xl gap-6 px-4 py-14">
        <h2 className="text-2xl font-semibold tracking-tight">Cách hệ thống hỗ trợ bạn</h2>
        <div className="grid gap-4 md:grid-cols-3">
          {STEPS.map(({ icon: Icon, title, text }, i) => (
            <div key={title} className="grid gap-3 rounded-xl border bg-background p-6">
              <div className="flex items-center gap-3">
                <span className="grid size-10 place-items-center rounded-lg bg-primary/10 text-primary"><Icon className="size-5" /></span>
                <span className="text-sm text-muted-foreground">Bước {i + 1}</span>
              </div>
              <h3 className="font-semibold">{title}</h3>
              <p className="text-sm text-muted-foreground">{text}</p>
            </div>
          ))}
        </div>
        <div className="flex items-start gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
          <ShieldCheck className="mt-0.5 size-5 shrink-0" />
          <p>AI không chấm điểm hay quyết định tuyển dụng. Điểm phù hợp do thuật toán tính trên kỹ năng, học vấn, kinh nghiệm và độ tương đồng nội dung;
            nhà tuyển dụng chỉ thấy họ tên, email của ứng viên khi đã mời phỏng vấn.</p>
        </div>
      </section>

      {/* nhóm ngành */}
      <section className="border-y bg-muted/30">
        <div className="mx-auto grid max-w-6xl gap-6 px-4 py-14">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <div className="grid gap-1">
              <h2 className="text-2xl font-semibold tracking-tight">Nhóm ngành nổi bật</h2>
              <p className="text-sm text-muted-foreground">{d ? `${d.categories} nhóm ngành, sắp xếp theo số tin đang tuyển` : "Đang tải…"}</p>
            </div>
            <Link to="/jobs" className="flex items-center gap-1 text-sm text-primary hover:underline">Tất cả việc làm <ArrowRight className="size-4" /></Link>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {cats?.map((c) => {
              const Icon = CAT_ICON[c.category] ?? BriefcaseBusiness
              return (
                <Link key={c.category} to={`/jobs?category=${encodeURIComponent(c.category)}`}
                  className="group grid gap-3 rounded-xl border bg-background p-4 transition-all hover:-translate-y-0.5 hover:border-primary hover:shadow-md">
                  <div className="flex items-start gap-3">
                    <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary transition-colors group-hover:bg-primary group-hover:text-primary-foreground">
                      <Icon className="size-5" />
                    </span>
                    <div className="grid gap-0.5">
                      <span className="line-clamp-2 text-sm font-medium leading-snug">{categoryName(c.category)}</span>
                      <span className="text-xs text-muted-foreground">{c.count.toLocaleString("vi-VN")} việc làm</span>
                    </div>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-muted">
                    <div className="h-full rounded-full bg-primary/70" style={{ width: `${(c.count / maxCat) * 100}%` }} />
                  </div>
                </Link>
              )
            })}
          </div>
          {d && d.by_category.length > 8 && (
            <Button variant="outline" className="mx-auto" onClick={() => setAllCats((v) => !v)}>
              {allCats ? "Thu gọn" : `Xem tất cả ${d.by_category.length} nhóm ngành`}
              <ChevronDown className={cn("size-4 transition-transform", allCats && "rotate-180")} />
            </Button>
          )}
        </div>
      </section>

      {/* thị trường việc làm */}
      {d && (
        <section className="mx-auto grid max-w-6xl gap-6 px-4 py-14">
          <div className="grid gap-1">
            <h2 className="text-2xl font-semibold tracking-tight">Bức tranh thị trường việc làm</h2>
            <p className="text-sm text-muted-foreground">Tổng hợp từ {d.jobs_open.toLocaleString("vi-VN")} tin đang tuyển trên hệ thống</p>
          </div>
          <div className="grid gap-4 lg:grid-cols-[1.5fr_1fr]">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2"><Wallet className="size-5 text-primary" />Mức lương trung bình theo nhóm ngành</CardTitle>
                <CardDescription>Triệu đồng/tháng, tính trên các tin có ghi mức lương</CardDescription>
              </CardHeader>
              <CardContent className="grid gap-3">
                {salary.map((r) => (
                  <div key={r.name} className="grid gap-1" title={`${r.count.toLocaleString("vi-VN")} tin có ghi lương`}>
                    <div className="flex justify-between gap-3 text-sm">
                      <span className="line-clamp-1">{r.name}</span>
                      <span className="shrink-0 font-medium tabular-nums">{r.avg.toLocaleString("vi-VN")} triệu</span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-muted">
                      <div className="h-full rounded-full bg-chart-1" style={{ width: `${(r.avg / maxSal) * 100}%` }} />
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2"><MapPin className="size-5 text-primary" />Nơi tuyển nhiều nhất</CardTitle>
                <CardDescription>Số tin đang tuyển theo tỉnh/thành</CardDescription>
              </CardHeader>
              <CardContent className="grid gap-3">
                {d.top_locations.map((l) => (
                  <Link key={l.location} to={`/jobs?location=${encodeURIComponent(l.location)}`} className="group grid gap-1">
                    <div className="flex justify-between text-sm">
                      <span className="font-medium group-hover:text-primary">{title(l.location)}</span>
                      <span className="tabular-nums text-muted-foreground">{l.count.toLocaleString("vi-VN")}</span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-muted">
                      <div className="h-full rounded-full bg-chart-2 transition-opacity group-hover:opacity-80" style={{ width: `${(l.count / maxLoc) * 100}%` }} />
                    </div>
                  </Link>
                ))}
              </CardContent>
            </Card>
          </div>
          {d.top_skills.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2"><Flame className="size-5 text-orange-500" />Kỹ năng được yêu cầu nhiều nhất</CardTitle>
                <CardDescription>Bấm vào một kỹ năng để xem các việc làm cần kỹ năng đó</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-wrap gap-2">
                {d.top_skills.map((s, i) => (
                  <Link key={s.skill} to={`/jobs?q=${encodeURIComponent(s.skill)}`}
                    className={cn("flex items-center gap-2 rounded-full border px-3 py-1 text-sm transition-colors hover:border-primary hover:text-primary",
                      i < 3 && "border-primary/40 bg-primary/5")}>
                    {s.skill}<span className="text-xs tabular-nums text-muted-foreground">{s.count.toLocaleString("vi-VN")}</span>
                  </Link>
                ))}
              </CardContent>
            </Card>
          )}
        </section>
      )}

      {/* việc làm */}
      <section className="border-y bg-muted/30">
        <div className="mx-auto grid max-w-6xl gap-4 px-4 py-14">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <h2 className="text-2xl font-semibold tracking-tight">Việc làm dành cho bạn</h2>
            <div className="flex rounded-lg border bg-background p-1 text-sm" role="tablist">
              {([["new", "Mới nhất"], ["salary", "Lương cao"]] as const).map(([k, l]) => (
                <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
                  className={cn("rounded-md px-3 py-1.5 transition-colors", tab === k ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:text-foreground")}>
                  {l}
                </button>
              ))}
            </div>
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            {jobs.data?.items.slice(0, 6).map((j) => <JobCard key={j.id} job={j} />)}
          </div>
          <Link to={`/jobs${tab === "salary" ? "?sort=salary" : ""}`} className={cn(buttonVariants({ variant: "outline" }), "mx-auto")}>
            Xem thêm việc làm <ArrowRight className="size-4" />
          </Link>
        </div>
      </section>

      {/* theo vai trò */}
      <section className="mx-auto grid max-w-6xl gap-6 px-4 py-14">
        <h2 className="text-2xl font-semibold tracking-tight">Một nền tảng, hai phía cùng có lợi</h2>
        <div className="grid gap-4 md:grid-cols-2">
          <RoleCard icon={Users} title="Dành cho ứng viên" items={FOR_CANDIDATE} tone="blue"
            cta={home ? { to: home, label: "Vào trang của tôi" } : { to: "/register", label: "Tạo tài khoản ứng viên" }} />
          <RoleCard icon={Building2} title="Dành cho nhà tuyển dụng" items={FOR_RECRUITER} tone="indigo"
            cta={home ? { to: home, label: "Vào trang của tôi" } : { to: "/register?role=recruiter", label: "Đăng tin tuyển dụng" }} />
        </div>
      </section>

      {/* câu hỏi thường gặp */}
      <section className="border-t bg-muted/30">
        <div className="mx-auto grid max-w-3xl gap-6 px-4 py-14">
          <h2 className="text-center text-2xl font-semibold tracking-tight">Câu hỏi thường gặp</h2>
          <div className="grid gap-3">
            {FAQ.map(([qq, a]) => (
              <details key={qq} className="group rounded-xl border bg-background px-5 py-4 [&_summary::-webkit-details-marker]:hidden">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-medium">
                  {qq}<ChevronDown className="size-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-180" />
                </summary>
                <p className="mt-3 text-sm text-muted-foreground">{a}</p>
              </details>
            ))}
          </div>
          <p className="text-center text-sm text-muted-foreground">
            Xem thêm tại <Link to="/privacy" className="text-primary hover:underline">Chính sách dữ liệu</Link>
          </p>
        </div>
      </section>
    </div>
  )
}

function RoleCard({ icon: Icon, title, items, cta, tone }: {
  icon: LucideIcon; title: string; items: { icon: LucideIcon; text: string }[]; cta: { to: string; label: string }; tone: "blue" | "indigo"
}) {
  return (
    <div className={cn("grid gap-5 rounded-2xl border p-6", tone === "blue" ? "bg-gradient-to-br from-blue-50 to-background" : "bg-gradient-to-br from-indigo-50 to-background")}>
      <div className="flex items-center gap-3">
        <span className={cn("grid size-11 place-items-center rounded-xl text-white", tone === "blue" ? "bg-primary" : "bg-indigo-600")}><Icon className="size-5" /></span>
        <h3 className="text-lg font-semibold">{title}</h3>
      </div>
      <ul className="grid gap-3">
        {items.map(({ icon: I, text }) => (
          <li key={text} className="flex items-start gap-3 text-sm"><I className="mt-0.5 size-4 shrink-0 text-primary" />{text}</li>
        ))}
      </ul>
      <Link to={cta.to} className={cn(buttonVariants(), "w-fit", tone === "indigo" && "bg-indigo-600 hover:bg-indigo-600/90")}>
        {cta.label}<ArrowRight className="size-4" />
      </Link>
    </div>
  )
}

// Minh họa (dữ liệu ví dụ, không phải dữ liệu thật): kết quả phân tích CV và mức phù hợp có giải thích
function HeroIllustration() {
  return (
    <div className="relative hidden lg:block" aria-hidden>
      <div className="absolute -inset-6 rounded-3xl bg-gradient-to-br from-blue-200/50 to-indigo-200/40 blur-2xl" />
      <div className="relative grid gap-4 rounded-2xl border bg-background p-5 shadow-xl">
        <div className="flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-lg bg-primary/10 text-primary"><FileUp className="size-5" /></span>
          <div className="grid leading-tight"><span className="text-sm font-medium">CV_[NAME].pdf</span><span className="text-xs text-muted-foreground">Đã ẩn danh · đã phân tích</span></div>
          <span className="ml-auto rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">Hoàn tất</span>
        </div>
        <div className="grid gap-1.5 rounded-lg bg-muted/60 p-3 text-xs">
          <span className="text-muted-foreground">Kỹ năng trích xuất (kèm trích dẫn)</span>
          <div className="flex flex-wrap gap-1">{["java", "spring boot", "mysql", "docker", "git"].map((s) => (
            <span key={s} className="rounded-full bg-background px-2 py-0.5 ring-1 ring-border">{s}</span>))}</div>
          <span className="text-muted-foreground italic">“3 năm phát triển API bằng Java Spring Boot…”</span>
        </div>
        {[["Java Backend Developer", 86], ["Kỹ sư phần mềm", 74], ["Lập trình viên PHP", 52]].map(([t, v]) => (
          <div key={t} className="flex items-center gap-3">
            <ScoreRing value={Number(v) / 100} size={44} stroke={5} />
            <div className="grid flex-1 leading-tight"><span className="text-sm font-medium">{t}</span>
              <span className="text-xs text-muted-foreground">Đáp ứng {Math.round(Number(v) / 20)}/5 kỹ năng yêu cầu</span></div>
          </div>
        ))}
        <span className="text-center text-[11px] text-muted-foreground">Minh họa giao diện</span>
      </div>
    </div>
  )
}
