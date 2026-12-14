// Trang chủ công khai: tìm kiếm nhanh, số liệu hệ thống, nhóm ngành, cách hoạt động, tin mới.
import { useQuery } from "@tanstack/react-query"
import { ArrowRight, BriefcaseBusiness, Building2, FileUp, Search, ShieldCheck, Sparkles, Target, Users } from "lucide-react"
import { useState, type FormEvent } from "react"
import { Link, useNavigate } from "react-router-dom"

import { JobCard, ScoreRing } from "@/components/common"
import { Button, buttonVariants } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { api } from "@/lib/api"
import { categoryName } from "@/lib/labels"

const STEPS = [
  { icon: FileUp, title: "Tải CV lên", text: "PDF, Word hoặc ảnh scan. Họ tên, email, số điện thoại… được ẩn danh trước khi phân tích." },
  { icon: Sparkles, title: "AI đọc và trích xuất", text: "Kỹ năng, học vấn, kinh nghiệm — mỗi thông tin kèm câu trích dẫn từ CV để kiểm chứng." },
  { icon: Target, title: "Gợi ý có giải thích", text: "Thuật toán so khớp CV với tin tuyển dụng, nêu rõ kỹ năng khớp và còn thiếu." },
]

export function HomePage() {
  const nav = useNavigate()
  const [q, setQ] = useState("")
  const ov = useQuery({ queryKey: ["overview"], queryFn: api.overview })
  const latest = useQuery({ queryKey: ["jobs", "home"], queryFn: () => api.jobs({ page: 1 }) })
  const search = (e: FormEvent) => { e.preventDefault(); nav(`/jobs?q=${encodeURIComponent(q)}`) }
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
          <form onSubmit={search} className="flex max-w-2xl gap-2 rounded-xl border bg-background p-2 shadow-sm">
            <div className="flex flex-1 items-center gap-2 px-2">
              <Search className="size-5 text-muted-foreground" />
              <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Chức danh, kỹ năng… (vd: kế toán, java)"
                className="border-0 shadow-none focus-visible:ring-0" />
            </div>
            <Button type="submit" size="lg" className="px-6">Tìm việc</Button>
          </form>
          <div className="grid max-w-2xl grid-cols-3 gap-4">
            {[
              { icon: BriefcaseBusiness, v: ov.data?.jobs_open, l: "việc làm đang tuyển" },
              { icon: Building2, v: ov.data?.companies, l: "nhà tuyển dụng" },
              { icon: Users, v: ov.data?.candidates, l: "ứng viên" },
            ].map(({ icon: Icon, v, l }) => (
              <div key={l} className="flex items-center gap-3">
                <Icon className="size-5 text-primary" />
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
      <section className="border-y bg-background">
        <div className="mx-auto grid max-w-6xl gap-6 px-4 py-14">
          <div className="flex items-end justify-between">
            <h2 className="text-2xl font-semibold tracking-tight">Nhóm ngành nổi bật</h2>
            <Link to="/jobs" className="flex items-center gap-1 text-sm text-primary hover:underline">Tất cả việc làm <ArrowRight className="size-4" /></Link>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {ov.data?.by_category.slice(0, 8).map((c) => (
              <Link key={c.category} to={`/jobs?category=${c.category}`}
                className="grid gap-1 rounded-xl border p-4 transition-colors hover:border-primary hover:bg-accent/40">
                <span className="line-clamp-2 text-sm font-medium">{categoryName(c.category)}</span>
                <span className="text-xs text-muted-foreground">{c.count.toLocaleString("vi-VN")} việc làm</span>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* tin mới */}
      <section className="mx-auto grid max-w-6xl gap-4 px-4 py-14">
        <h2 className="text-2xl font-semibold tracking-tight">Việc làm mới nhất</h2>
        <div className="grid gap-3 md:grid-cols-2">
          {latest.data?.items.slice(0, 6).map((j) => <JobCard key={j.id} job={j} />)}
        </div>
        <div className="grid justify-items-center gap-3 rounded-2xl bg-primary px-6 py-10 text-center text-primary-foreground">
          <h3 className="text-2xl font-semibold">Bạn là nhà tuyển dụng?</h3>
          <p className="max-w-xl text-primary-foreground/80">Đăng tin và xem ngay danh sách ứng viên đã được xếp hạng theo mức phù hợp, kèm giải thích cho từng hồ sơ.</p>
          <Link to="/register?role=recruiter" className={buttonVariants({ variant: "secondary", size: "lg" })}>Đăng tin tuyển dụng</Link>
        </div>
      </section>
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
