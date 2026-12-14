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
