// Báo cáo tuyển dụng của nhà tuyển dụng: phễu, thời gian, phỏng vấn, thư mời, lý do từ chối, điểm thuật toán so với lựa chọn.
import { useQuery } from "@tanstack/react-query"
import { ChartColumn, FileSignature, Flag, Timer, Users } from "lucide-react"
import { useState } from "react"
import { Link } from "react-router-dom"

import { EmptyState, Loading, PageHeader, StatCard } from "@/components/common"
import { AlgorithmCard, FunnelCard, InterviewsCard, OffersCard, RejectionsCard, SourcingCard, TimingCard, days } from "@/components/report"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { api } from "@/lib/api"
import { pct } from "@/lib/labels"

const PERIOD: Record<string, string> = { all: "Toàn bộ thời gian", "30": "30 ngày qua", "90": "90 ngày qua", "180": "180 ngày qua" }

export function RecruiterReportPage() {
  const [job, setJob] = useState("all")
  const [period, setPeriod] = useState("all")
  const jobs = useQuery({ queryKey: ["my-jobs"], queryFn: api.myJobs })
  const params = { job_id: job === "all" ? undefined : Number(job), days: period === "all" ? undefined : Number(period) }
  const q = useQuery({ queryKey: ["recruit-report", params], queryFn: () => api.recruitReport(params), placeholderData: (p) => p })
  const r = q.data
  const jobItems = { all: "Tất cả tin", ...Object.fromEntries(jobs.data?.map((j) => [String(j.id), j.title]) ?? []) }
  return (
    <>
      <PageHeader icon={ChartColumn} title="Báo cáo tuyển dụng"
        description="Thống kê lại các bước bạn đã làm trên hệ thống — không thay đổi điểm hay trạng thái hồ sơ nào"
        actions={<div className="flex flex-wrap gap-2">
          <Select items={jobItems} value={job} onValueChange={(v) => v && setJob(v)}>
            <SelectTrigger className="w-60" aria-label="Lọc theo tin"><SelectValue /></SelectTrigger>
            <SelectContent>{Object.entries(jobItems).map(([k, l]) => <SelectItem key={k} value={k}>{l}</SelectItem>)}</SelectContent>
          </Select>
          <Select items={PERIOD} value={period} onValueChange={(v) => v && setPeriod(v)}>
            <SelectTrigger className="w-44" aria-label="Khoảng thời gian"><SelectValue /></SelectTrigger>
            <SelectContent>{Object.entries(PERIOD).map(([k, l]) => <SelectItem key={k} value={k}>{l}</SelectItem>)}</SelectContent>
          </Select>
        </div>} />

      {q.isLoading && <Loading />}
      {r && r.applications === 0 && (
        <EmptyState icon={ChartColumn} title="Chưa có hồ sơ trong phạm vi đã chọn" description="Báo cáo sẽ có số liệu khi tin của bạn nhận hồ sơ ứng tuyển." />
      )}
      {r && r.applications > 0 && (
        <>
          <div className="grid grid-cols-2 gap-3 md:gap-4 lg:grid-cols-4">
            <StatCard icon={Users} label="Hồ sơ" value={r.applications} hint={`${r.funnel[2].count} được mời phỏng vấn`} />
            <StatCard icon={Timer} label="Thời gian tuyển" value={days(r.timing.to_hire.median_days)} hint={`trung vị · ${r.timing.to_hire.n} người đã tuyển`} tone="violet" />
            <StatCard icon={Flag} label="Đạt phỏng vấn" value={r.interviews.pass_rate != null ? pct(r.interviews.pass_rate) : "—"}
              hint={`${r.interviews.pass + r.interviews.fail} vòng đã kết luận`} tone="amber" />
            <StatCard icon={FileSignature} label="Nhận lời mời" value={r.offers.acceptance_rate != null ? pct(r.offers.acceptance_rate) : "—"}
              hint={`${r.offers.accepted}/${r.offers.sent} thư mời`} tone="green" />
          </div>

          <div className="grid gap-6 lg:grid-cols-5">
            <FunnelCard r={r} className="lg:col-span-3" />
            <TimingCard r={r} className="lg:col-span-2" />
          </div>
          <div className="grid gap-6 lg:grid-cols-5">
            <InterviewsCard r={r} className="lg:col-span-3" />
            <OffersCard r={r} className="lg:col-span-2" />
          </div>
          <div className="grid gap-6 lg:grid-cols-5">
            <AlgorithmCard r={r} className="lg:col-span-3" />
            <RejectionsCard r={r} className="lg:col-span-2" />
          </div>
          {r.sourcing && <SourcingCard s={r.sourcing} />}

          {r.per_job && r.per_job.length > 1 && (
            <Card>
              <CardHeader>
                <CardTitle>Theo từng tin</CardTitle>
                <CardDescription>Số hồ sơ đã tới từng bước · thời gian tuyển là trung vị số ngày từ lúc nộp tới khi nhận lời</CardDescription>
              </CardHeader>
              <CardContent className="overflow-x-auto">
                <table className="w-full min-w-[640px] text-sm">
                  <thead className="text-left text-xs text-muted-foreground">
                    <tr className="border-b">
                      <th className="py-2 pr-3 font-medium">Tin tuyển dụng</th>
                      {["Hồ sơ", "Phỏng vấn", "Mời nhận việc", "Đã tuyển", "Từ chối", "Thời gian tuyển"].map((h) => (
                        <th key={h} className="px-2 py-2 text-right font-medium">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {r.per_job.map((j) => (
                      <tr key={j.job_id} className="border-b last:border-0 hover:bg-muted/40">
                        <td className="py-2 pr-3">
                          <Link to={`/recruiter/jobs/${j.job_id}`} className="font-medium hover:text-primary">{j.title}</Link>
                          {!j.is_open && <Badge variant="outline" className="ml-2">Đã đóng</Badge>}
                        </td>
                        {[j.applicants, j.interview, j.offered, j.hired, j.rejected].map((v, i) => (
                          <td key={i} className="px-2 py-2 text-right tabular-nums">{v}</td>
                        ))}
                        <td className="px-2 py-2 text-right tabular-nums">{days(j.time_to_hire)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </CardContent>
            </Card>
          )}
        </>
      )}
    </>
  )
}
