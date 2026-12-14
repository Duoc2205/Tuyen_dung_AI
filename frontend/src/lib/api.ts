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
  source: string
  created_at: string
}
export type JobInput = Omit<Job, "id" | "company_id" | "source" | "created_at">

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
  created_at: string
}

export interface JobMatch {
  job: Job
  score: number
  breakdown: ScoreBreakdown
}

export interface Application {
  id: number
  job_id: number
  cv_id: number
  candidate_id: number
  status: AppStatus
  score: number | null
  score_breakdown: ScoreBreakdown | null
  note: string | null
  created_at: string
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
  if (res.status === 401 && token) {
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

const json = (body: unknown) => JSON.stringify(body)

export const api = {
  login: (email: string, password: string) =>
    request<{ access_token: string }>("/api/auth/login", {
      method: "POST",
      body: new URLSearchParams({ username: email, password }),
    }),
  register: (b: { email: string; password: string; full_name: string; role: Role; company_name?: string }) =>
    request<User>("/api/auth/register", { method: "POST", body: json(b) }),
  me: () => request<User>("/api/auth/me"),

  jobs: (p: { q?: string; category?: string; page?: number }) => {
    const qs = new URLSearchParams(Object.entries(p).filter(([, v]) => v !== undefined && v !== "").map(([k, v]) => [k, String(v)]))
    return request<{ total: number; items: Job[] }>(`/api/jobs?${qs}`)
  },
  job: (id: number) => request<Job>(`/api/jobs/${id}`),
  myJobs: () => request<Job[]>("/api/jobs/mine"),
  createJob: (b: JobInput) => request<Job>("/api/jobs", { method: "POST", body: json(b) }),
  updateJob: (id: number, b: JobInput) => request<Job>(`/api/jobs/${id}`, { method: "PUT", body: json(b) }),
  closeJob: (id: number) => request<void>(`/api/jobs/${id}`, { method: "DELETE" }),

  myCVs: () => request<CV[]>("/api/cvs"),
  uploadCV: (file: File) => {
    const fd = new FormData()
    fd.append("file", file)
    return request<CV>("/api/cvs", { method: "POST", body: fd })
  },

  matchJobs: (cvId: number, k = 10) => request<JobMatch[]>(`/api/match/jobs?cv_id=${cvId}&k=${k}`),

  chatHistory: (cvId: number) => request<ChatMsg[]>(`/api/chat/${cvId}`),
  chatSend: (cvId: number, message: string) => request<ChatMsg>(`/api/chat/${cvId}`, { method: "POST", body: json({ message }) }),
  chatClear: (cvId: number) => request<void>(`/api/chat/${cvId}`, { method: "DELETE" }),

  apply: (job_id: number, cv_id: number) => request<Application>("/api/applications", { method: "POST", body: json({ job_id, cv_id }) }),
  myApplications: () => request<Application[]>("/api/applications/mine"),
  jobApplications: (jobId: number) => request<Application[]>(`/api/applications/job/${jobId}`),
  updateApplication: (id: number, b: { status?: AppStatus; note?: string }) =>
    request<Application>(`/api/applications/${id}`, { method: "PATCH", body: json(b) }),

  categories: () => request<Category[]>("/api/admin/categories"),
  stats: () => request<Record<string, Record<string, number> | number>>("/api/admin/stats"),
  users: () => request<User[]>("/api/admin/users"),
  setUserActive: (id: number, is_active: boolean) =>
    request<User>(`/api/admin/users/${id}`, { method: "PATCH", body: json({ is_active }) }),
}
