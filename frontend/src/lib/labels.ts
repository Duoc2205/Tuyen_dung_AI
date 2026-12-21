// Nhãn hiển thị tiếng Việt cho các giá trị enum từ backend.
export const EDU_LABEL: Record<string, string> = {
  khong_yeu_cau: "Không yêu cầu",
  thcs: "THCS",
  thpt: "THPT",
  trung_cap: "Trung cấp",
  cao_dang: "Cao đẳng",
  dai_hoc: "Đại học",
  thac_si: "Thạc sĩ",
  tien_si: "Tiến sĩ",
}

export const STATUS_LABEL: Record<string, string> = {
  submitted: "Đã nộp",
  reviewing: "Đang xem xét",
  interview: "Phỏng vấn",
  offered: "Đã mời nhận việc",
  rejected: "Từ chối",
  hired: "Đã tuyển",
}

export const PARSE_LABEL: Record<string, string> = {
  pending: "Chờ xử lý",
  processing: "Đang phân tích",
  done: "Đã phân tích",
  failed: "Lỗi",
}

export const ROLE_LABEL: Record<string, string> = { candidate: "Ứng viên", recruiter: "Nhà tuyển dụng", admin: "Quản trị viên" }

export const categoryName = (slug: string | null | undefined) => {
  if (!slug) return "—"
  const s = slug.replaceAll("_", " ")
  return s.charAt(0).toUpperCase() + s.slice(1)
}

export const months = (m: number) => (m >= 12 ? `${Math.floor(m / 12)} năm${m % 12 ? ` ${m % 12} tháng` : ""}` : `${m} tháng`)

export const STATUS_ORDER = ["submitted", "reviewing", "interview", "offered", "hired", "rejected"] as const

// màu huy hiệu trạng thái hồ sơ (Tailwind)
// màu thanh/chấm theo trạng thái hồ sơ (biểu đồ phễu, phân bố)
export const STATUS_BAR: Record<string, string> = {
  submitted: "bg-slate-300", reviewing: "bg-blue-400", interview: "bg-violet-500", offered: "bg-amber-400", hired: "bg-emerald-500", rejected: "bg-rose-300",
}

export const STATUS_STYLE: Record<string, string> = {
  submitted: "bg-slate-100 text-slate-700",
  reviewing: "bg-blue-50 text-blue-700",
  interview: "bg-violet-50 text-violet-700",
  offered: "bg-amber-50 text-amber-700",
  hired: "bg-emerald-50 text-emerald-700",
  rejected: "bg-rose-50 text-rose-700",
}

export const salary = (min: number | null, max: number | null) => {
  if (min == null && max == null) return "Thỏa thuận"
  if (min != null && max != null) return min === max ? `${min} triệu` : `${min} – ${max} triệu`
  return min != null ? `Từ ${min} triệu` : `Đến ${max} triệu`
}

export const timeAgo = (iso: string) => {
  const s = (Date.now() - new Date(iso).getTime()) / 1000
  if (s < 60) return "vừa xong"
  if (s < 3600) return `${Math.floor(s / 60)} phút trước`
  if (s < 86400) return `${Math.floor(s / 3600)} giờ trước`
  if (s < 30 * 86400) return `${Math.floor(s / 86400)} ngày trước`
  return new Date(iso).toLocaleDateString("vi-VN")
}

export const fmtDateTime = (iso: string) =>
  new Date(iso).toLocaleString("vi-VN", { weekday: "short", day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" })

export const pct = (x: number | null | undefined) => `${Math.round((x ?? 0) * 100)}%`

// tên thành phần điểm (tdai.scoring)
export const PART_LABEL: Record<string, string> = {
  skills: "Kỹ năng", semantic: "Tương đồng ngữ nghĩa", education: "Học vấn", experience: "Kinh nghiệm",
}

export function notificationText(n: { type: string; data: Record<string, unknown> }) {
  const d = n.data
  if (n.type === "cv_parsed") return d.status === "done" ? "CV của bạn đã phân tích xong" : `Phân tích CV lỗi: ${d.error ?? ""}`
  if (n.type === "new_application") return `Ứng viên mới ứng tuyển “${d.job_title ?? "tin tuyển dụng"}” (phù hợp ${Math.round(Number(d.score ?? 0) * 100)}%)`
  if (n.type === "application_withdrawn") return `Một ứng viên đã rút hồ sơ khỏi “${d.job_title ?? "tin tuyển dụng"}”`
  if (n.type === "interview_scheduled")
    return `${d.rescheduled ? "Lịch phỏng vấn đã đổi" : "Bạn được mời phỏng vấn"} “${d.job_title ?? ""}”: ${fmtDateTime(String(d.at))} · ${d.location ?? ""}`
  if (n.type === "job_match") return `Việc làm mới phù hợp với CV của bạn (${Math.round(Number(d.score ?? 0) * 100)}%): “${d.job_title ?? ""}”`
  if (n.type === "interview_cancelled") return `Lịch phỏng vấn “${d.job_title ?? ""}” đã bị hủy`
  if (n.type === "application_status")
    return `Hồ sơ “${d.job_title ?? ""}” chuyển sang: ${STATUS_LABEL[String(d.status)] ?? d.status}${d.auto ? " (sàng lọc sơ bộ tự động theo điểm phù hợp)" : ""}`
  if (n.type === "offer_response") return `Ứng viên ${d.accepted ? "đã NHẬN" : "đã TỪ CHỐI"} lời mời nhận việc “${d.job_title ?? ""}”`
  if (n.type === "interview_reminder")
    return `Nhắc lịch: ${d.for === "recruiter" ? "phỏng vấn ứng viên cho" : "bạn có buổi phỏng vấn"} “${d.job_title ?? ""}” lúc ${fmtDateTime(String(d.at))} · ${d.location ?? ""}`
  if (n.type === "job_closed") return `Tin “${d.job_title ?? ""}” đã tự đóng vì hết hạn nộp hồ sơ`
  return n.type
}

// "hà nội, hồ chí minh" -> "Hà Nội, Hồ Chí Minh" (địa điểm VietJobs lưu chữ thường)
export const titleCase = (s: string) => s.replace(/(^|[\s,(/-])\p{L}/gu, (m) => m.toUpperCase())
