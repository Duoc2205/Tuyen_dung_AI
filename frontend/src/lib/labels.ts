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

// hình thức làm việc (tdai.taxonomy.WORK_TYPES)
export const WORK_TYPE_LABEL: Record<string, string> = {
  full_time: "Toàn thời gian", part_time: "Bán thời gian, thời vụ", freelance: "Freelance, cộng tác viên", internship: "Thực tập",
}
// nguồn việc làm ngoài (services/sources) — tin hiển thị lại phải ghi rõ nguồn
export const SOURCE_LABEL: Record<string, string> = { freelancer: "Freelancer.com", jobicy: "Jobicy", remotive: "Remotive", himalayas: "Himalayas" }
export const SOURCE_HOME: Record<string, string> = {
  freelancer: "https://www.freelancer.com", jobicy: "https://jobicy.com", remotive: "https://remotive.com", himalayas: "https://himalayas.app",
}
export const isExternal = (j: { external_url?: string | null }) => !!j.external_url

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

// ---- quy trình tuyển dụng (khớp backend/app/services/pipeline.py) ----
// bước kế tiếp hợp lệ; "interview" phải hẹn lịch, "offered" phải gửi lời mời, "hired" do ứng viên nhận lời / NTD xác nhận
export const FLOW: Record<string, string[]> = {
  submitted: ["reviewing", "interview", "rejected"], reviewing: ["interview", "offered", "rejected"],
  interview: ["offered", "rejected"], offered: ["hired", "rejected"], rejected: ["reviewing"], hired: [],
}
export const REJECT_LABEL: Record<string, string> = {
  skills: "Kỹ năng chưa đáp ứng", experience: "Kinh nghiệm chưa phù hợp", interview: "Kết quả phỏng vấn",
  filled: "Vị trí đã tuyển đủ", no_show: "Không tham gia phỏng vấn", other: "Lý do khác",
}
export const MODE_LABEL: Record<string, string> = { onsite: "Trực tiếp", online: "Trực tuyến", phone: "Điện thoại" }
export const CRITERIA: { key: "expertise" | "problem_solving" | "communication" | "attitude"; label: string; hint: string }[] = [
  { key: "expertise", label: "Chuyên môn", hint: "Kiến thức, kỹ năng nghề theo yêu cầu vị trí" },
  { key: "problem_solving", label: "Giải quyết vấn đề", hint: "Tư duy, cách tiếp cận tình huống/bài tập" },
  { key: "communication", label: "Giao tiếp", hint: "Trình bày rõ ràng, lắng nghe" },
  { key: "attitude", label: "Thái độ, phù hợp", hint: "Tinh thần làm việc, phù hợp văn hóa nhóm" },
]
export const REC_LABEL: Record<string, string> = { strong_yes: "Rất nên tuyển", yes: "Nên tuyển", maybe: "Cân nhắc", no: "Chưa phù hợp" }
export const REC_STYLE: Record<string, string> = {
  strong_yes: "bg-emerald-600 text-white", yes: "bg-emerald-50 text-emerald-700", maybe: "bg-amber-50 text-amber-700", no: "bg-rose-50 text-rose-700",
}
export const fmtDate = (iso: string) => new Date(iso.length === 10 ? iso + "T00:00:00" : iso).toLocaleDateString("vi-VN")
export const fmtTime = (iso: string) => new Date(iso).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })
// số ngày còn lại đến hết ngày isoDate: 0 = hôm nay, âm = đã quá hạn
export const daysLeft = (isoDate: string | null | undefined) =>
  isoDate ? Math.floor((new Date(isoDate + "T23:59:59").getTime() - Date.now()) / 86400000) : null

// một dòng nhật ký hồ sơ; view = ai đang xem (ứng viên không thấy lý do nội bộ — backend đã lọc)
export const RESULT_LABEL: Record<string, string> = { pass: "Đạt", fail: "Không đạt" }

export function eventText(e: { type: string; actor: string; data: Record<string, unknown> }, view: "recruiter" | "candidate") {
  const d = e.data
  const at = d.at ? fmtDateTime(String(d.at)) : ""
  switch (e.type) {
    case "applied":
      return (view === "candidate" ? "Bạn đã nộp hồ sơ" : `Ứng viên nộp hồ sơ${d.score != null ? ` · phù hợp ${pct(Number(d.score))}` : ""}`)
        + (d.invited ? " · từ lời mời ứng tuyển" : "")
    case "status":
      return d.auto ? `Sàng lọc sơ bộ tự động: điểm phù hợp đạt ngưỡng ${pct(Number(d.threshold))} → “Đang xem xét”`
        : `Chuyển sang “${STATUS_LABEL[String(d.to)] ?? d.to}”`
    case "interview_scheduled": return `Hẹn phỏng vấn vòng ${d.round}: ${at} · ${MODE_LABEL[String(d.mode)] ?? ""}`
    case "interview_rescheduled": return `Đổi lịch phỏng vấn vòng ${d.round}: ${at}`
    case "interview_cancelled": return `Hủy lịch phỏng vấn vòng ${d.round}`
    case "interview_response":
      return `${view === "candidate" ? "Bạn" : "Ứng viên"} ${d.response === "confirmed" ? "xác nhận tham gia" : "xin đổi lịch"} vòng ${d.round}${d.note ? `: “${d.note}”` : ""}`
    case "interview_reminded": return view === "candidate" ? `Nhà tuyển dụng nhắc lịch phỏng vấn vòng ${d.round}` : `Nhắc ứng viên lịch phỏng vấn vòng ${d.round}`
    case "interview_done": return `Đã phỏng vấn vòng ${d.round}`
    case "interview_no_show": return view === "candidate" ? `Bạn vắng mặt buổi phỏng vấn vòng ${d.round}` : `Ứng viên vắng mặt phỏng vấn vòng ${d.round}`
    case "interview_result": return `Kết luận vòng ${d.round}: ${RESULT_LABEL[String(d.result)] ?? d.result}`
    case "scorecard": return `Đánh giá vòng ${d.round}: ${REC_LABEL[String(d.recommendation)] ?? ""} · ${Number(d.avg).toFixed(1)}/5`
    case "offer_sent": return `${d.updated ? "Cập nhật" : "Gửi"} lời mời nhận việc · hạn trả lời ${fmtDate(String(d.deadline))}`
    case "offer_expired": return `Lời mời quá hạn trả lời (${fmtDate(String(d.deadline))})`
    case "offer_answered": return `${view === "candidate" ? "Bạn" : "Ứng viên"} ${d.accepted ? "nhận lời mời nhận việc" : "từ chối lời mời nhận việc"}`
    case "hired": return "Nhà tuyển dụng xác nhận đã nhận việc"
    case "rejected":
      return (d.offer_withdrawn ? "Rút lời mời nhận việc" : "Từ chối hồ sơ") + (view === "recruiter" && d.reason ? ` · ${REJECT_LABEL[String(d.reason)] ?? d.reason}` : "")
    case "reopened": return "Mở lại hồ sơ"
    default: return e.type
  }
}

export const INVITE_LABEL: Record<string, string> = { sent: "Đã mời · chờ ứng viên", applied: "Đã nộp hồ sơ", declined: "Không quan tâm" }

// tên thành phần điểm (tdai.scoring)
export const PART_LABEL: Record<string, string> = {
  skills: "Kỹ năng", semantic: "Tương đồng ngữ nghĩa", education: "Học vấn", experience: "Kinh nghiệm",
}

export function notificationText(n: { type: string; data: Record<string, unknown> }) {
  const d = n.data
  if (n.type === "cv_parsed") return d.status === "done" ? "CV của bạn đã phân tích xong" : `Phân tích CV lỗi: ${d.error ?? ""}`
  if (n.type === "new_application")
    return `${d.invited ? "Ứng viên bạn mời đã nộp hồ sơ" : "Ứng viên mới ứng tuyển"} “${d.job_title ?? "tin tuyển dụng"}” (phù hợp ${Math.round(Number(d.score ?? 0) * 100)}%)`
  if (n.type === "job_invite")
    return `${d.company ?? "Nhà tuyển dụng"} mời bạn ứng tuyển “${d.job_title ?? ""}” (phù hợp ${Math.round(Number(d.score ?? 0) * 100)}%)`
  if (n.type === "application_withdrawn") return `Một ứng viên đã rút hồ sơ khỏi “${d.job_title ?? "tin tuyển dụng"}”`
  if (n.type === "interview_scheduled")
    return `${d.rescheduled ? "Lịch phỏng vấn đã đổi" : "Bạn được mời phỏng vấn"}${d.round && Number(d.round) > 1 ? ` vòng ${d.round}` : ""} “${d.job_title ?? ""}”: ${fmtDateTime(String(d.at))} · ${d.location ?? ""}`
  if (n.type === "job_match")
    return `${d.external ? "Việc mới từ trang việc làm khác" : "Việc làm mới"} phù hợp với CV của bạn (${Math.round(Number(d.score ?? 0) * 100)}%): “${d.job_title ?? ""}”${Number(d.more) > 0 ? ` và ${d.more} việc khác` : ""}`
  if (n.type === "interview_cancelled") return `Lịch phỏng vấn “${d.job_title ?? ""}” đã bị hủy`
  if (n.type === "application_status")
    return `Hồ sơ “${d.job_title ?? ""}” chuyển sang: ${STATUS_LABEL[String(d.status)] ?? d.status}${d.auto ? " (sàng lọc sơ bộ tự động theo điểm phù hợp)" : ""}${d.message ? " · có thư từ nhà tuyển dụng" : ""}`
  if (n.type === "offer_response") return `Ứng viên ${d.accepted ? "đã NHẬN" : "đã TỪ CHỐI"} lời mời nhận việc “${d.job_title ?? ""}”`
  if (n.type === "interview_no_show")
    return `Nhà tuyển dụng ghi nhận bạn vắng mặt buổi phỏng vấn vòng ${d.round} “${d.job_title ?? ""}” — hãy liên hệ nếu muốn hẹn lại`
  if (n.type === "interview_reminder")
    return `${d.manual ? "Nhà tuyển dụng nhắc" : "Nhắc lịch"}: ${d.for === "recruiter" ? "phỏng vấn ứng viên cho" : "bạn có buổi phỏng vấn"} “${d.job_title ?? ""}” lúc ${fmtDateTime(String(d.at))} · ${d.location ?? ""}`
  if (n.type === "job_closed") return `Tin “${d.job_title ?? ""}” đã tự đóng vì hết hạn nộp hồ sơ`
  if (n.type === "interview_response")
    return `Ứng viên ${d.response === "confirmed" ? "xác nhận tham gia" : "XIN ĐỔI LỊCH"} phỏng vấn vòng ${d.round} “${d.job_title ?? ""}”${d.note ? `: ${d.note}` : ""}`
  if (n.type === "offer_sent") return `Bạn nhận được lời mời nhận việc “${d.job_title ?? ""}” · trả lời trước ${fmtDate(String(d.deadline))}`
  if (n.type === "offer_expired")
    return d.for === "recruiter" ? `Lời mời nhận việc “${d.job_title ?? ""}” đã quá hạn, ứng viên chưa trả lời` : `Lời mời nhận việc “${d.job_title ?? ""}” đã quá hạn trả lời`
  return n.type
}

// "hà nội, hồ chí minh" -> "Hà Nội, Hồ Chí Minh" (địa điểm VietJobs lưu chữ thường)
export const titleCase = (s: string) => s.replace(/(^|[\s,(/-])\p{L}/gu, (m) => m.toUpperCase())
