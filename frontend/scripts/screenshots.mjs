// Chụp ảnh màn hình các trang chính của 3 phân hệ cho báo cáo (chương 4) -> docs/screenshots/*.png.
// Dùng dữ liệu demo (backend/scripts/seed_demo.py) trên hệ thống đang chạy; chỉ đọc, không lưu thay đổi
// (riêng trang trợ lý AI: gửi một câu hỏi nếu hội thoại đang trống).
// Ảnh có thể lên repo công khai: che họ tên/email/công ty của mọi tài khoản không thuộc dữ liệu demo
// (tài khoản người dùng tự tạo khi thử), danh sách người dùng chỉ lọc tài khoản demo.
//   cd frontend && DEMO_PASSWORD=<mật khẩu seed_demo in ra> node scripts/screenshots.mjs [http://localhost]
// Tài khoản quản trị lấy từ ADMIN_EMAIL / ADMIN_PASSWORD trong ../.env (không in ra).
import { chromium } from "@playwright/test"
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, statSync } from "node:fs"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..")
const out = join(root, "docs", "screenshots")
const base = (process.argv[2] || process.env.E2E_BASE_URL || "http://localhost").replace(/\/$/, "")
const DOMAIN = "demo.tuyendungai.vn"
const demoPw = process.env.DEMO_PASSWORD
if (!demoPw) throw new Error("Thiếu DEMO_PASSWORD (mật khẩu chung do seed_demo.py in ra)")
const env = Object.fromEntries((existsSync(join(root, ".env")) ? readFileSync(join(root, ".env"), "utf8") : "")
  .split(/\r?\n/).filter((l) => /^\s*[A-Z_]+=/.test(l)).map((l) => [l.split("=")[0].trim(), l.slice(l.indexOf("=") + 1).trim()]))
mkdirSync(out, { recursive: true })
for (const f of readdirSync(out)) if (/^\d\d-.*\.png$/.test(f)) rmSync(join(out, f))  // xóa ảnh cũ (số thứ tự có thể đổi)

async function api(path, { token, form, json } = {}) {
  const headers = token ? { Authorization: `Bearer ${token}` } : {}
  let body
  if (form) body = new URLSearchParams(form)
  if (json) { body = JSON.stringify(json); headers["Content-Type"] = "application/json" }
  const r = await fetch(base + "/api" + path, { method: body ? "POST" : "GET", headers, body })
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`)
  return r.json()
}
const login = async (email, password) => (await api("/auth/login", { form: { username: email, password } })).access_token

// --- thông tin cần che: tài khoản, công ty ngoài dữ liệu demo ---
const adminToken = env.ADMIN_EMAIL && env.ADMIN_PASSWORD ? await login(env.ADMIN_EMAIL, env.ADMIN_PASSWORD) : null
const isDemo = (email) => email.endsWith("@" + DOMAIN) || email.endsWith("@example.com")
const hide = new Set()
if (adminToken) {
  for (const u of await api("/admin/users", { token: adminToken })) if (!isDemo(u.email)) { hide.add(u.full_name); hide.add(u.email) }
  const own = await api("/admin/jobs?source=user&size=100", { token: adminToken })
  const demoCompany = (await api("/jobs/mine", { token: await login(`ntd@${DOMAIN}`, demoPw) }))[0]?.company_id
  for (const j of own.items) if (j.company_id !== demoCompany && j.company_name) hide.add(j.company_name)
}
const OTHER_EMAIL = /[\w.+-]+@(?!demo\.tuyendungai\.vn|example\.com)[\w-]+\.[\w.]+/
const masks = (page) => [page.getByText(OTHER_EMAIL), ...[...hide].filter(Boolean).map((t) => page.getByText(t))]
const shotOpts = (page) => ({ mask: masks(page), maskColor: "#d4d4d8", animations: "disabled" })

const browser = await chromium.launch()
const errors = []
let shot = 0

async function session(token) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: "vi-VN" })
  if (token) await ctx.addInitScript((t) => localStorage.setItem("tdai_token", t), token)
  const page = await ctx.newPage()
  page.on("console", (m) => m.type() === "error" && errors.push(`${page.url()}: ${m.text()}`))
  page.on("pageerror", (e) => errors.push(`${page.url()}: ${e.message}`))
  return { ctx, page }
}

async function settle(page) {
  await page.waitForLoadState("networkidle", { timeout: 15000 }).catch(() => {})
  await page.waitForFunction(() => !document.querySelector(".animate-spin, [data-slot=skeleton]"), null, { timeout: 15000 }).catch(() => {})
  await page.waitForTimeout(1200) // biểu đồ Recharts chạy hiệu ứng ~1 s
}

async function capture(page, name, { path, full = false, target, before } = {}) {
  if (path) await page.goto(base + path)
  await settle(page)
  if (before) { await before(page); await settle(page) }
  const file = join(out, `${String(++shot).padStart(2, "0")}-${name}.png`)
  if (target) await page.locator(target).first().screenshot({ path: file, ...shotOpts(page) })
  else if (full) {  // kéo cao khung nhìn thay vì fullPage: thanh bên cao 100vh mới phủ hết trang
    const h = await page.evaluate(() => document.documentElement.scrollHeight)
    await page.setViewportSize({ width: 1440, height: Math.max(900, h) })
    await page.waitForTimeout(800)
    await page.screenshot({ path: file, ...shotOpts(page) })
    await page.setViewportSize({ width: 1440, height: 900 })
  } else await page.screenshot({ path: file, ...shotOpts(page) })
  console.log(`  ${file.slice(root.length + 1)}  ${Math.round(statSync(file).size / 1024)} KB`)
}

// --- dữ liệu cần định vị: tin, hồ sơ demo ---
const ntd = await login(`ntd@${DOMAIN}`, demoPw)
const jobs = await api("/jobs/mine", { token: ntd })
const backendJob = jobs.find((j) => j.auto_review_min != null) ?? jobs[0]
const apps = await api(`/applications/job/${backendJob.id}`, { token: ntd })
const interviewApp = apps.find((a) => a.status === "interview") ?? apps[0]
const allApps = (await Promise.all(jobs.map((j) => api(`/applications/job/${j.id}`, { token: ntd })))).flat()
const roundsApp = allApps.find((a) => a.rounds >= 2) ?? interviewApp  // hồ sơ có 2 vòng phỏng vấn + phiếu đánh giá
const pastApp = apps.find((a) => a.status === "interview" && a.interview_at && new Date(a.interview_at) < new Date()) ?? interviewApp
const freshApp = apps.find((a) => a.status === "submitted") ?? apps[0]
const soonApp = apps.find((a) => a.status === "interview" && a.interview_at && new Date(a.interview_at) > new Date()) ?? interviewApp
const roomOf = async (app, pick) => (await api(`/applications/${app.id}/timeline`, { token: ntd })).interviews.find(pick)
const soonRound = await roomOf(soonApp, (i) => i.status === "scheduled")
const scoredRound = await roomOf(roundsApp, (i) => i.result)

console.log("Khách")
let s = await session()
await capture(s.page, "khach-trang-chu", { path: "/", full: true })
await capture(s.page, "khach-tim-viec", { path: "/jobs?q=python" })
const IT = "công_nghệ_thông_tin_kỹ_thuật_số"
await capture(s.page, "khach-linh-vuc-con", { path: `/jobs?category=${encodeURIComponent(IT)}`, full: true })
// chi tiết: tin toàn thời gian của công ty (nguồn Jobicy/Remotive) — nội dung dự án freelance ngẫu nhiên, khó kiểm soát
const extJob = (await api("/jobs?origin=external&work_type=full_time&category=" + encodeURIComponent(IT) + "&size=1")).items?.[0]
  ?? (await api("/jobs?origin=external&size=1")).items?.[0]
if (extJob) {
  // danh sách: lọc Toàn thời gian (tin của công ty) — dự án freelance mới nhất thay đổi liên tục, có thể lẫn tin rác
  await capture(s.page, "khach-viec-trang-ngoai", { path: `/jobs?origin=external&work_type=full_time&category=${encodeURIComponent(IT)}` })
  await capture(s.page, "khach-chi-tiet-tin-ngoai", { path: `/jobs/${extJob.id}`, full: true })
} else console.log("  (chưa có tin từ trang ngoài: Quản trị -> Đồng bộ ngay rồi chụp lại)")
await capture(s.page, "khach-chi-tiet-tin", { path: `/jobs/${backendJob.id}`, full: true })
await capture(s.page, "khach-thi-truong", { path: "/market", full: true })
await capture(s.page, "khach-dang-nhap", { path: "/login" })
await s.ctx.close()

console.log("Ứng viên")
s = await session(await login(`ungvien@${DOMAIN}`, demoPw))
await capture(s.page, "ungvien-tong-quan", { path: "/candidate", full: true })
await capture(s.page, "ungvien-cv-da-phan-tich", { path: "/cvs", full: true })
await capture(s.page, "ungvien-goi-y-theo-linh-vuc", {  // gợi ý theo CV: chọn nhóm ngành hợp nhất -> lĩnh vực con, hình thức, nguồn
  path: "/cvs",
  before: async (p) => {
    await p.getByRole("button", { name: "Gợi ý việc làm phù hợp" }).first().click()
    const box = p.locator("[data-testid=recommendations]")
    await box.getByRole("button", { name: /·\s*\d/ }).first().click()
    await box.getByText(/Lĩnh vực con của/).waitFor()
    await box.evaluate((el) => window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 80))  // chừa thanh tiêu đề dính
  },
})
await capture(s.page, "ungvien-tim-them-trang-khac", {  // hộp thoại xem trước từ khóa sẽ gửi (chỉ GET, không gọi trang ngoài)
  path: "/cvs",
  before: async (p) => {
    await p.getByRole("button", { name: "Gợi ý việc làm phù hợp" }).first().click()
    await p.getByRole("button", { name: "Tìm thêm trên trang khác" }).first().click()
    await p.getByText(/lượt hôm nay/).waitFor()
  },
})
await capture(s.page, "ungvien-muc-phu-hop", { path: `/jobs/${backendJob.id}`, full: true })
await capture(s.page, "ungvien-da-ung-tuyen", { path: "/applications", full: true })
await capture(s.page, "ungvien-viec-da-luu", { path: "/saved" })
await capture(s.page, "ungvien-thu-them-ky-nang", { path: "/skills", full: true })
await capture(s.page, "ungvien-tro-ly-ai", {
  path: "/chat",
  before: async (p) => {
    if (await p.getByLabel("Sao chép câu trả lời").count()) return
    await p.getByPlaceholder("Hỏi về CV hoặc việc làm…").fill("Vì sao việc đầu tiên phù hợp với tôi? Tôi còn thiếu kỹ năng gì?")
    await p.getByRole("button", { name: "Gửi" }).click()
    await p.getByLabel("Sao chép câu trả lời").first().waitFor({ timeout: 30000 })
  },
})
await s.ctx.close()

console.log("Nhà tuyển dụng")
s = await session(ntd)
await capture(s.page, "ntd-tong-quan", { path: "/recruiter", full: true })
await capture(s.page, "ntd-tin-cua-toi", { path: "/recruiter/jobs" })
await capture(s.page, "ntd-ung-vien-xep-hang", { path: `/recruiter/jobs/${backendJob.id}`, full: true })
await capture(s.page, "ntd-ung-vien-tiem-nang", { path: `/recruiter/jobs/${backendJob.id}?view=talent`, full: true })
await capture(s.page, "ntd-chi-tiet-ho-so", { path: `/recruiter/applications/${roundsApp.id}`, full: true })
await capture(s.page, "ntd-lich-phong-van", { path: "/recruiter/interviews", full: true })
if (soonRound) await capture(s.page, "ntd-phong-phong-van", { path: `/recruiter/applications/${soonApp.id}/interviews/${soonRound.id}`, full: true })
if (scoredRound) await capture(s.page, "ntd-ket-luan-vong", { path: `/recruiter/applications/${roundsApp.id}/interviews/${scoredRound.id}` })
await capture(s.page, "ntd-bao-cao", { path: "/recruiter/reports", full: true })
await capture(s.page, "ntd-hen-phong-van", {
  path: `/recruiter/applications/${freshApp.id}`, target: "[role=dialog]",
  before: async (p) => {
    await p.getByRole("button", { name: "Mời phỏng vấn" }).first().click()
    await p.getByRole("dialog").waitFor()
  },
})
await s.page.keyboard.press("Escape")
await capture(s.page, "ntd-phieu-danh-gia", {
  path: `/recruiter/applications/${pastApp.id}`, target: "[role=dialog]",
  before: async (p) => {
    await p.getByRole("button", { name: "Đánh giá" }).first().click()
    const d = p.getByRole("dialog")
    await d.waitFor()
    for (const [i, n] of [[0, 4], [1, 4], [2, 5], [3, 4]]) await d.getByRole("radiogroup").nth(i).getByRole("radio").nth(n - 1).click().catch(() => {})
  },
})
await s.page.keyboard.press("Escape")
await capture(s.page, "ntd-kiem-tra-tin", {
  path: "/recruiter/jobs",
  target: "[role=dialog]",
  before: async (p) => {  // thêm câu có tuổi + giới tính vào mô tả để thấy cảnh báo; đóng hộp thoại, không lưu
    await p.getByRole("button", { name: "Sửa" }).first().click()
    const d = p.getByRole("dialog")
    const desc = d.locator("textarea").first()
    await desc.fill((await desc.inputValue()) + "\nƯu tiên nam, tuổi từ 22 đến 30.")
    await d.getByRole("button", { name: "Kiểm tra tin" }).click()
    await d.getByRole("button", { name: "Kiểm tra lại" }).waitFor({ timeout: 30000 })
    await d.evaluate((el) => { el.style.maxHeight = "none" })  // chụp trọn hộp thoại
  },
})
await s.page.keyboard.press("Escape")
await s.ctx.close()

if (adminToken) {
  console.log("Quản trị")
  s = await session(adminToken)
  await capture(s.page, "admin-thong-ke", { path: "/admin", full: true })
  await capture(s.page, "admin-nguoi-dung", {
    path: "/admin/users", before: (p) => p.getByPlaceholder("Tìm theo họ tên, email…").fill(DOMAIN),
  })
  await capture(s.page, "admin-tin-tuyen-dung", {  // lọc tin do NTD đăng (demo): tin trang ngoài mới nhất có thể lẫn tin rác
    path: "/admin/jobs", before: (p) => p.getByRole("button", { name: "Nhà tuyển dụng", exact: true }).click(),
  })
  await capture(s.page, "admin-nguon-viec-ngoai", { path: "/admin/jobs", target: "[data-slot=card]:has-text('Việc làm từ trang khác')" })
  await capture(s.page, "admin-danh-muc", { path: "/admin/categories", full: true })
  await s.ctx.close()
} else console.log("Bỏ qua quản trị: không có ADMIN_EMAIL / ADMIN_PASSWORD trong .env")

await browser.close()
if (errors.length) { console.log(`\nLỗi console (${errors.length}):`); for (const e of errors) console.log("  " + e) }
console.log(`\n${shot} ảnh -> docs/screenshots/`)
