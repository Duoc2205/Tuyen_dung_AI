// Client gọi API backend (FastAPI). Token JWT lưu ở localStorage.
export type Role = "candidate" | "recruiter" | "admin"

export interface User {
  id: number
  email: string
  full_name: string
  role: Role
  is_active: boolean
  company_id: number | null
  created_at: string
  consent_at?: string | null
  job_alerts?: boolean
  phone?: string | null
  discoverable?: boolean
}

export interface Job {
  id: number
  company_id: number | null
  title: string
  category: string | null
  description: string
  requirements: string
  skills: string[]
  edu_min: string
  exp_months: number
  location: string | null
  salary_min: number | null
  salary_max: number | null
  is_open: boolean
  deadline: string | null          // hạn nộp (yyyy-mm-dd); quá hạn hệ thống tự đóng tin
  auto_review_min?: number | null  // sàng lọc sơ bộ (điểm >= mức này tự chuyển "Đang xem xét") — chỉ NTD sở hữu tin / quản trị nhận được
  source: string                   // user | vietjobs | freelancer | jobicy | remotive | himalayas
  company_name: string | null
  created_at: string
  work_type: string | null         // full_time | part_time | freelance | internship
  subcategory?: string | null      // lĩnh vực con trong nhóm ngành
  subcategory_name?: string | null
  external_url?: string | null     // tin nguồn ngoài: ứng tuyển trên trang gốc
  pay_text?: string | null         // thù lao theo đơn vị gốc của nguồn ngoài
}
export type JobInput = Omit<Job, "id" | "company_id" | "source" | "created_at" | "company_name" | "subcategory" | "subcategory_name" | "external_url" | "pay_text">

export interface ParsedCV {
  title: string | null
  technical_skills: string[]
  soft_skills: string[]
  languages: string[]
  education_level: string | null
  total_experience_months: number
  sections?: string[]
  read_method?: string
  // chỉ có khi trích xuất bằng LLM: câu trích dẫn đã kiểm chứng + giá trị bị loại vì không có bằng chứng
  evidence?: Record<string, { value: unknown; evidence: string }[]>
  dropped?: { field: string; value: unknown; evidence: string | null }[]
}

export interface CV {
  id: number
  filename: string
  parse_status: "pending" | "processing" | "done" | "failed"
  parse_method: string | null
  parse_error: string | null
  parsed: ParsedCV | null
  category_suggestions: { category: string; score: number }[] | null
  created_at: string
}

export type AppStatus = "submitted" | "reviewing" | "interview" | "offered" | "rejected" | "hired"
export interface ScoreBreakdown {
  total: number
  parts: Record<string, number | null>
  matched_skills: string[]
  missing_skills: string[]
  cv_education: string | null
  cv_experience_months: number
  reasons: string[]
}
export interface ChatMsg {
  id: number
  role: "user" | "assistant"
  content: string
  source?: "llm" | "rule" | null   // rule = chế độ cơ bản (trả lời theo mẫu, không dùng LLM)
  created_at: string
}

export interface JobMatch {
  job: Job
  score: number
  breakdown: ScoreBreakdown
}

// Thử thêm kỹ năng: điểm do thuật toán tính lại trên bản sao CV (không sửa CV)
export interface WhatIfItem {
  job: Job
  before: number
  after: number
  delta: number
  parts_before: Record<string, number | null>
  parts_after: Record<string, number | null>
  newly_matched: string[]
  still_missing: string[]
}
export interface WhatIf {
  added: string[]
  items: WhatIfItem[]
  summary: { jobs: number; improved: number; avg_before: number; avg_after: number }
}
// Kiểm tra tin trước khi đăng (quy tắc + thống kê tin tương tự, không dùng AI)
export interface JobCheck {
  bias: { key: string; label: string; severity: "high" | "medium"; match: string; quote: string; advice: string }[]
  completeness: { field: string; text: string }[]
  similar: { n: number; examples: { id: number; title: string; company_name: string | null; similarity: number }[] }
  suggested_skills: { skill: string; share: number }[]
  salary: { n: number; p25: number | null; median: number | null; p75: number | null; position?: "low" | "typical" | "high" }
  experience_median: number | null
  category_votes: { category: string; share: number }[]
  category_ok: boolean
  matching_candidates: number
  match_threshold: number
  ok: boolean
}
// Thị trường việc làm (thống kê mô tả trên tin đang mở; lương = điểm giữa khoảng, triệu/tháng)
export interface Quant { n: number; p25: number | null; median: number | null; p75: number | null }
export interface Market {
  category: string | null
  jobs: number
  with_salary: number
  salary: Quant
  salary_by_experience: (Quant & { band: string })[]
  salary_by_category: (Quant & { category: string })[]
  experience: { band: string; count: number }[]
  education: { level: string; count: number }[]
  top_skills: { skill: string; count: number; share: number }[]
  top_locations: { location: string; count: number }[]
}
export interface SkillGain { skill: string; jobs_requiring: number; jobs: number; avg_gain: number; max_gain: number }

export interface Application {
  id: number
  job_id: number
  cv_id: number
  candidate_id: number
  status: AppStatus
  score: number | null
  score_breakdown: ScoreBreakdown | null
  interview_at: string | null
  interview_location: string | null
  offer_response: "accepted" | "declined" | null
  offer_salary: number | null
  offer_start: string | null
  offer_deadline: string | null
  offer_message: string | null
  offered_at: string | null
  job_title: string | null
  company_name: string | null
  rounds: number                                       // số vòng phỏng vấn (không tính vòng đã hủy)
  interview_response: "confirmed" | "reschedule" | null  // phản hồi của ứng viên cho vòng đang chờ
  created_at: string
}

// thông tin nội bộ chỉ NTD thấy
export interface RecruiterApplication extends Application {
  note: string | null              // ghi chú hồ sơ của NTD
  rating: number | null            // điểm phiếu đánh giá phỏng vấn trung bình (1–5), do người chấm
  reject_reason: RejectReason | null
}

export type RejectReason = "skills" | "experience" | "interview" | "filled" | "no_show" | "other"
export type InterviewMode = "onsite" | "online" | "phone"
export type Recommendation = "strong_yes" | "yes" | "maybe" | "no"
export interface Scorecard {
  ratings: Partial<Record<"expertise" | "problem_solving" | "communication" | "attitude", number>>
  recommendation: Recommendation
  comment: string
  avg: number
  by?: string
  at?: string
}
export interface Interview {
  id: number
  application_id: number
  round: number
  at: string
  duration_min: number
  mode: InterviewMode
  location: string
  interviewer: string | null
  message: string | null
  status: "scheduled" | "done" | "no_show" | "cancelled"
  candidate_response: "confirmed" | "reschedule" | null
  response_note: string | null
  scorecard?: Scorecard | null
  notes?: string | null            // ghi chú người phỏng vấn — nội bộ
  result?: "pass" | "fail" | null  // kết luận vòng — nội bộ
  reminded_at?: string | null
  created_at: string
}
export interface InterviewInput {
  at: string
  location: string
  duration_min: number
  mode: InterviewMode
  interviewer?: string | null
  message?: string | null
  force?: boolean
}
export interface TimelineEvent {
  id: number
  actor: "candidate" | "recruiter" | "system"
  type: string
  data: Record<string, unknown>
  public: boolean
  created_at: string
}
export interface Timeline { events: TimelineEvent[]; interviews: Interview[] }
export interface CalendarItem {
  interview: Interview
  application_id: number
  job_id: number
  job_title: string
  app_status: AppStatus
  score: number | null
  candidate: string | null
}
export interface TodoItem {
  kind: "reschedule" | "offer_expired" | "need_scorecard" | "need_result" | "offer_due" | "stale"
  application_id: number
  job_id: number
  job_title: string
  candidate: string | null
  at: string
  round?: number
  note?: string | null
  interview_id?: number
}
export interface OfferInput { salary: number | null; start_date: string | null; deadline: string; message: string | null }

export interface ApplicantDetail {
  application: RecruiterApplication
  job: Job
  cv_text: string | null
  parsed: ParsedCV | null
  parse_method: string | null
  category_suggestions: { category: string; score: number }[] | null
  contact: { full_name: string; email: string; phone: string | null } | null
  rank: number
  total_applicants: number
}

export interface RecruiterSummary {
  company_name: string | null
  avg_score: number | null
  daily: { date: string; count: number }[]                 // 14 ngày gần nhất
  top_missing_skills: { skill: string; count: number }[]   // kỹ năng ứng viên hay thiếu so với yêu cầu
  jobs_open: number
  jobs_total: number
  applicants: number
  new_7d: number
  by_status: Record<AppStatus, number>
  per_job: { job_id: number; title: string; is_open: boolean; applicants: number; new_7d: number
    by_status: Record<AppStatus, number>; avg_score: number | null; top_score: number | null }[]
  recent: Application[]
  upcoming_interviews: Application[]
  todo: TodoItem[]
}

export interface Notification {
  id: number
  type: "cv_parsed" | "new_application" | "application_status" | string
  data: Record<string, unknown>
  read: boolean
  created_at: string
}

export interface Overview {
  jobs_open: number
  external_open: number
  companies: number
  categories: number
  candidates: number
  by_category: { category: string; count: number }[]
  salary_by_category: { category: string; avg: number; count: number }[]  // triệu VND/tháng
  top_locations: { location: string; count: number }[]
  top_skills: { skill: string; count: number }[]
}

export interface AdminStats {
  users_by_role: Record<string, number>
  jobs_open: number
  jobs_total: number
  jobs_by_category: Record<string, number>
  cvs_by_status: Record<string, number>
  cvs_by_method: Record<string, number>
  applications_by_status: Record<string, number>
  avg_score: number | null
  timeline: { date: string; users: number; cvs: number; applications: number }[]
  companies: number
  users_locked: number
  jobs_by_source: Record<string, number>                         // user (NTD đăng) | vietjobs
  chat: { questions: number; by_source: Record<string, number> }  // câu trả lời: rule (cơ bản) | llm
  recent_users: { id: number; full_name: string; email: string; role: Role; created_at: string }[]
  top_companies: { name: string; jobs: number; applications: number }[]
  skills_gap: { skill: string; jobs: number; cv_share: number | null }[]  // cung - cầu kỹ năng
  pipeline: RecruitReport  // quy trình tuyển dụng toàn hệ thống (không có per_job)
}

// Báo cáo tuyển dụng (GET /api/applications/recruiter/report) — chỉ thống kê lại thao tác đã ghi, không đổi hồ sơ
type Timing = { median_days: number | null; n: number }
export interface RecruitReport {
  job_id?: number | null
  days?: number | null
  applications: number
  funnel: { stage: AppStatus; count: number; rate: number | null; step_rate: number | null }[]
  timing: { first_response: Timing; to_interview: Timing; to_offer: Timing; to_hire: Timing }
  interviews: {
    total: number; by_status: Record<"scheduled" | "done" | "no_show" | "cancelled", number>; candidates: number; multi_round: number
    pass: number; fail: number; pass_rate: number | null; no_show_rate: number | null
    answered: number; confirmed: number; confirm_rate: number | null
    scorecards: number; avg_rating: number | null; recommendations: Record<"strong_yes" | "yes" | "maybe" | "no", number>
  }
  offers: { sent: number; accepted: number; declined: number; pending: number; expired: number; acceptance_rate: number | null; median_salary: number | null }
  rejections: { total: number; reasons: { reason: string; count: number }[]; by_stage: Record<string, number> }
  algorithm: {
    groups: Record<"advanced" | "screened_out" | "pending", { n: number; avg_score: number | null }>
    top_k: number; advanced: number; advanced_in_top_k: number; advanced_in_top_k_rate: number | null
  }
  per_job?: { job_id: number; title: string; is_open: boolean; applicants: number; interview: number; offered: number; hired: number;
    rejected: number; time_to_hire: number | null }[]
  // tìm ứng viên chủ động (chỉ có ở báo cáo của NTD)
  sourcing?: { sent: number; applied: number; declined: number; pending: number; apply_rate: number | null; to_apply: Timing; avg_score: number | null }
}

// Tìm ứng viên tiềm năng (NTD) — chỉ ứng viên đã cho phép tìm thấy hồ sơ, bản ẩn danh, xếp bằng thuật toán so khớp
export type InviteStatus = "sent" | "applied" | "declined"
export interface Invitation {
  id: number; cv_id: number | null; score: number | null; status: InviteStatus; message: string | null
  created_at: string; responded_at: string | null
}
export interface TalentCandidate {
  cv_id: number
  score: number
  breakdown: ScoreBreakdown
  profile: Pick<ParsedCV, "title" | "technical_skills" | "soft_skills" | "languages" | "education_level" | "total_experience_months">
  categories: { category: string; score: number }[]
  invite: Invitation | null
}
export interface TalentPool { job_id: number; pool: number; ready: boolean; invite_left: number; invited: Invitation[]; candidates: TalentCandidate[] }
export interface MyInvitation extends Invitation {
  job_id: number; job_title: string; company_name: string | null; location: string | null
  salary_min: number | null; salary_max: number | null; deadline: string | null; job_open: boolean
}

// lọc gợi ý theo CV: nhóm ngành -> lĩnh vực con, hình thức làm việc, nguồn tin (máy chủ lọc ngay trong truy vấn vector)
export type MatchFilter = Pick<JobQuery, "category" | "subcategory" | "work_type" | "origin">
// ứng viên tự tìm thêm việc cho một CV trên trang khác: xem trước đúng từ khóa sẽ gửi (nhóm ngành + kỹ năng, tối đa 3), rồi mới tìm
export type ExternalPreview = { queries: string[]; sources: string[]; remaining: number; daily: number }
export type ExternalSearch = { queries: string[]; found: number; other_industry: number; new: number; failed: string[]; remaining: number; jobs: JobMatch[] }

export interface JobQuery {
  q?: string
  category?: string
  location?: string
  salary_min?: number
  exp_max?: number
  subcategory?: string
  work_type?: string
  origin?: "internal" | "external"
  sort?: "new" | "salary"
  page?: number
}

export interface Facets {
  total: number
  all_work_types: number  // số tin mọi hình thức (cho tab "Tất cả")
  categories: { category: string; count: number; subs: { slug: string; name: string; count: number }[] }[]
  work_types: { slug: string; name: string; count: number }[]
  sources: { source: string; count: number }[]
}

export interface SourceRun {
  source: string; started_at: string; finished_at: string | null; trigger: string
  fetched: number; created: number; updated: number; closed: number; error: string | null; queries: string[]
}
export interface SourcesStatus {
  enabled: boolean; hours: string; running: boolean; queries: string[]
  sources: { source: string; name: string; url: string; open: number; total: number; last: SourceRun | null }[]
  runs: SourceRun[]
}

export interface Category {
  slug: string
  name: string
}

const TOKEN_KEY = "tdai_token"
export const getToken = () => localStorage.getItem(TOKEN_KEY)
export const setToken = (t: string | null) => (t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY))

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  const token = getToken()
  if (token) headers.set("Authorization", `Bearer ${token}`)
  if (init.body && !(init.body instanceof FormData) && !(init.body instanceof URLSearchParams))
    headers.set("Content-Type", "application/json")
  const res = await fetch(path, { ...init, headers })
  if (res.status === 401 && token && getToken() === token) {   // bỏ qua request cũ trả về sau khi đã đăng xuất/xóa tài khoản
    setToken(null)
    window.location.assign("/login")
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    const detail = Array.isArray(body.detail) ? body.detail.map((d: { msg: string }) => d.msg).join("; ") : body.detail
    throw new ApiError(res.status, detail || `Lỗi ${res.status}`)
  }
  return (res.status === 204 ? undefined : await res.json()) as T
}

// Tải file (CSV...) kèm token rồi lưu xuống máy
async function download(path: string, fallbackName: string) {
  const token = getToken()
  const res = await fetch(path, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
  if (!res.ok) throw new ApiError(res.status, `Lỗi ${res.status}`)
  const name = /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") ?? "")?.[1] ?? fallbackName
  const url = URL.createObjectURL(await res.blob())
  const a = Object.assign(document.createElement("a"), { href: url, download: name })
  a.click()
  URL.revokeObjectURL(url)
}

const json = (body: unknown) => JSON.stringify(body)
const qs = (p: object) =>
  new URLSearchParams(Object.entries(p).filter(([, v]) => v !== undefined && v !== "" && v !== null).map(([k, v]) => [k, String(v)]))

export const api = {
  login: (email: string, password: string) =>
    request<{ access_token: string }>("/api/auth/login", {
      method: "POST",
      body: new URLSearchParams({ username: email, password }),
    }),
  register: (b: { email: string; password: string; full_name: string; role: Role; company_name?: string; consent: boolean }) =>
    request<User>("/api/auth/register", { method: "POST", body: json(b) }),
  me: () => request<User>("/api/auth/me"),

  updateProfile: (b: { full_name: string; company_name?: string; company_description?: string; job_alerts?: boolean; phone?: string; discoverable?: boolean }) =>
    request<User>("/api/auth/me", { method: "PATCH", body: json(b) }),
  company: () => request<{ id: number; name: string; description: string | null } | null>("/api/auth/company"),
  exportMyData: () => download("/api/auth/me/data", "du-lieu-cua-toi.json"),
  deleteAccount: (password: string) => request<void>("/api/auth/me", { method: "DELETE", body: json({ password }) }),
  // đổi mật khẩu: phiên cũ ở thiết bị khác hết hiệu lực, phiên này nhận token mới
  changePassword: async (old_password: string, new_password: string) => {
    const r = await request<{ access_token: string }>("/api/auth/password", { method: "POST", body: json({ old_password, new_password }) })
    setToken(r.access_token)
  },

  jobs: (p: JobQuery) => request<{ total: number; items: Job[] }>(`/api/jobs?${qs(p)}`),
  overview: () => request<Overview>("/api/jobs/overview"),
  facets: (p: Pick<JobQuery, "work_type" | "origin">) => request<Facets>(`/api/jobs/facets?${qs(p)}`),
  job: (id: number) => request<Job>(`/api/jobs/${id}`),
  similarJobs: (id: number) => request<Job[]>(`/api/jobs/${id}/similar`),
  myJobs: () => request<Job[]>("/api/jobs/mine"),
  createJob: (b: JobInput) => request<Job>("/api/jobs", { method: "POST", body: json(b) }),
  updateJob: (id: number, b: JobInput) => request<Job>(`/api/jobs/${id}`, { method: "PUT", body: json(b) }),
  closeJob: (id: number) => request<void>(`/api/jobs/${id}`, { method: "DELETE" }),
  savedJobs: () => request<Job[]>("/api/jobs/saved"),
  saveJob: (id: number) => request<void>(`/api/jobs/${id}/save`, { method: "PUT" }),
  unsaveJob: (id: number) => request<void>(`/api/jobs/${id}/save`, { method: "DELETE" }),

  myCVs: () => request<CV[]>("/api/cvs"),
  uploadCV: (file: File) => {
    const fd = new FormData()
    fd.append("file", file)
    return request<CV>("/api/cvs", { method: "POST", body: fd })
  },
  deleteCV: (id: number) => request<void>(`/api/cvs/${id}`, { method: "DELETE" }),

  matchJobs: (cvId: number, k = 10, f: MatchFilter = {}) => request<JobMatch[]>(`/api/match/jobs?${qs({ cv_id: cvId, k, ...f })}`),
  externalPreview: (cvId: number) => request<ExternalPreview>(`/api/match/external/${cvId}`),
  externalSearch: (cvId: number, k = 10) => request<ExternalSearch>(`/api/match/external/${cvId}?k=${k}`, { method: "POST" }),
  matchJob: (jobId: number, cvId: number) => request<JobMatch>(`/api/match/job/${jobId}?cv_id=${cvId}`),
  whatIf: (cvId: number, skills: string[], k = 10) =>
    request<WhatIf>("/api/match/what-if", { method: "POST", body: JSON.stringify({ cv_id: cvId, add_skills: skills, k }) }),
  market: (category?: string | null) => request<Market>(`/api/jobs/market${category ? `?category=${encodeURIComponent(category)}` : ""}`),
  checkJob: (body: JobInput, jobId?: number) =>
    request<JobCheck>(`/api/jobs/check${jobId ? `?job_id=${jobId}` : ""}`, { method: "POST", body: JSON.stringify(body) }),
  skillGains: (cvId: number, k = 10) => request<SkillGain[]>(`/api/match/skill-gains?cv_id=${cvId}&k=${k}`),

  chatHistory: (cvId: number) => request<ChatMsg[]>(`/api/chat/${cvId}`),
  chatSend: (cvId: number, message: string) => request<ChatMsg>(`/api/chat/${cvId}`, { method: "POST", body: json({ message }) }),
  chatClear: (cvId: number) => request<void>(`/api/chat/${cvId}`, { method: "DELETE" }),

  apply: (job_id: number, cv_id: number) => request<Application>("/api/applications", { method: "POST", body: json({ job_id, cv_id }) }),
  myApplications: () => request<Application[]>("/api/applications/mine"),
  answerOffer: (id: number, accept: boolean) =>
    request<Application>(`/api/applications/${id}/offer`, { method: "POST", body: JSON.stringify({ accept }) }),
  bulkStatus: (ids: number[], status: AppStatus, extra: { reason?: RejectReason; message?: string } = {}) =>
    request<{ updated: number; found: number; skipped: number }>("/api/applications/bulk-status",
      { method: "POST", body: JSON.stringify({ ids, status, ...extra }) }),
  withdrawApplication: (id: number) => request<void>(`/api/applications/${id}`, { method: "DELETE" }),
  jobApplications: (jobId: number) => request<RecruiterApplication[]>(`/api/applications/job/${jobId}`),
  exportApplicants: (jobId: number) => download(`/api/applications/job/${jobId}/export`, `ung-vien-tin-${jobId}.csv`),
  scheduleInterview: (id: number, b: { at: string; location: string }) =>
    request<Application>(`/api/applications/${id}/interview`, { method: "PUT", body: json(b) }),
  cancelInterview: (id: number) => request<Application>(`/api/applications/${id}/interview`, { method: "DELETE" }),
  updateApplication: (id: number, b: { status?: AppStatus; note?: string; reason?: RejectReason; message?: string }) =>
    request<RecruiterApplication>(`/api/applications/${id}`, { method: "PATCH", body: json(b) }),
  addInterview: (appId: number, b: InterviewInput) =>
    request<Interview>(`/api/applications/${appId}/interviews`, { method: "POST", body: json(b) }),
  updateInterview: (iid: number, b: InterviewInput) => request<Interview>(`/api/interviews/${iid}`, { method: "PATCH", body: json(b) }),
  cancelRound: (iid: number) => request<Interview>(`/api/interviews/${iid}`, { method: "DELETE" }),
  saveScorecard: (iid: number, b: { ratings: Scorecard["ratings"]; recommendation: Recommendation; comment: string }) =>
    request<Interview>(`/api/interviews/${iid}/scorecard`, { method: "PUT", body: json(b) }),
  respondInterview: (iid: number, response: "confirmed" | "reschedule", note?: string) =>
    request<Interview>(`/api/interviews/${iid}/respond`, { method: "POST", body: json({ response, note }) }),
  downloadIcs: (iid: number) => download(`/api/interviews/${iid}/ics`, `phong-van-${iid}.ics`),
  interviewCalendar: () => request<CalendarItem[]>("/api/interviews/calendar"),
  sendOffer: (appId: number, b: OfferInput) =>
    request<Application>(`/api/applications/${appId}/offer-letter`, { method: "PUT", body: json(b) }),
  saveInterviewNotes: (iid: number, notes: string) =>
    request<Interview>(`/api/interviews/${iid}/notes`, { method: "PUT", body: json({ notes }) }),
  remindInterview: (iid: number) => request<Interview>(`/api/interviews/${iid}/remind`, { method: "POST" }),
  markAttendance: (iid: number, attended: boolean) =>
    request<Interview>(`/api/interviews/${iid}/attendance`, { method: "POST", body: json({ attended }) }),
  roundResult: (iid: number, result: "pass" | "fail") =>
    request<Interview>(`/api/interviews/${iid}/result`, { method: "PUT", body: json({ result }) }),
  timeline: (appId: number) => request<Timeline>(`/api/applications/${appId}/timeline`),
  applicantDetail: (id: number) => request<ApplicantDetail>(`/api/applications/${id}/detail`),
  recruiterSummary: () => request<RecruiterSummary>("/api/applications/recruiter/summary"),
  recruitReport: (p: { job_id?: number; days?: number }) => {
    const q = new URLSearchParams(Object.entries(p).filter(([, v]) => v != null).map(([k, v]) => [k, String(v)]))
    return request<RecruitReport>(`/api/applications/recruiter/report${q.size ? `?${q}` : ""}`)
  },

  talent: (jobId: number, limit = 20) => request<TalentPool>(`/api/talent/job/${jobId}?limit=${limit}`),
  invite: (jobId: number, cv_id: number, message: string | null) =>
    request<Invitation>(`/api/talent/job/${jobId}/invite`, { method: "POST", body: json({ cv_id, message }) }),
  myInvitations: () => request<MyInvitation[]>("/api/talent/invitations/mine"),
  declineInvitation: (id: number) => request<Invitation>(`/api/talent/invitations/${id}/decline`, { method: "POST" }),

  notifications: () => request<{ unread: number; items: Notification[] }>("/api/notifications"),
  readAllNotifications: () => request<void>("/api/notifications/read-all", { method: "POST" }),
  readNotification: (id: number) => request<void>(`/api/notifications/${id}/read`, { method: "POST" }),

  categories: () => request<Category[]>("/api/admin/categories"),
  saveCategory: (c: Category) => request<Category>("/api/admin/categories", { method: "PUT", body: json(c) }),
  deleteCategory: (slug: string) => request<void>(`/api/admin/categories/${encodeURIComponent(slug)}`, { method: "DELETE" }),
  stats: (days = 30) => request<AdminStats>(`/api/admin/stats?days=${days}`),
  sources: () => request<SourcesStatus>("/api/admin/sources"),
  syncSources: () => request<{ started: boolean }>("/api/admin/sources/sync", { method: "POST" }),
  adminJobs: (p: { q?: string; state?: string; source?: string; page?: number }) => request<{ total: number; items: Job[] }>(`/api/admin/jobs?${qs(p)}`),
  setJobOpen: (id: number, is_open: boolean) => request<Job>(`/api/admin/jobs/${id}`, { method: "PATCH", body: json({ is_open }) }),
  users: () => request<User[]>("/api/admin/users"),
  setUserActive: (id: number, is_active: boolean) =>
    request<User>(`/api/admin/users/${id}`, { method: "PATCH", body: json({ is_active }) }),
  resetUserPassword: (id: number) => request<{ temp_password: string }>(`/api/admin/users/${id}/password`, { method: "POST" }),
  deleteUser: (id: number) => request<void>(`/api/admin/users/${id}`, { method: "DELETE" }),
}
