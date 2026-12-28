import { existsSync, readFileSync } from "node:fs"
import path from "node:path"

import { expect, test, type Page } from "@playwright/test"

// Kịch bản chính của 3 phân hệ (đề cương mục 8.1):
// nhà tuyển dụng đăng tin -> ứng viên tải CV, chờ phân tích, xem gợi ý, ứng tuyển -> nhà tuyển dụng thấy ứng viên đã xếp hạng.
const CV_FILE = path.resolve(import.meta.dirname, "../../data/processed/synthetic_vi/docs/vi_00016.pdf") // Java Developer
const run = Date.now().toString(36)
const JOB_TITLE = `Java Backend Developer E2E ${run}`
const JOB2_TITLE = `Java Spring Engineer E2E ${run}`   // tin thứ hai: NTD tìm ứng viên tiềm năng và mời

// Bản Docker có Content-Security-Policy: bài nào làm trình duyệt báo vi phạm CSP thì trượt
const cspErrors: string[] = []
test.beforeEach(({ page }) => {
  cspErrors.length = 0
  page.on("console", (m) => { if (/Content Security Policy/i.test(m.text())) cspErrors.push(m.text()) })
})
test.afterEach(() => expect(cspErrors).toEqual([]))

async function register(page: Page, role: "candidate" | "recruiter", email: string) {
  await page.goto("/register")
  await page.getByRole("button", { name: role === "candidate" ? "Tôi tìm việc" : "Tôi tuyển dụng" }).click()
  await page.getByLabel("Họ tên").fill(role === "candidate" ? "Ứng viên E2E" : "NTD E2E")
  if (role === "recruiter") await page.getByLabel("Tên công ty").fill(`Công ty E2E ${run}`)
  await page.getByLabel("Email").fill(email)
  await page.getByLabel(/Mật khẩu/).fill("Passw0rd!")
  await page.getByRole("checkbox").check()                                  // đồng ý xử lý dữ liệu (bắt buộc)
  await page.getByRole("button", { name: "Đăng ký" }).click()
  await expect(page).not.toHaveURL(/\/register/, { timeout: 20000 })     // container vừa khởi động: yêu cầu đầu có thể chậm
}

async function postJob(page: Page, title: string) {
  await page.getByRole("button", { name: "Đăng tin mới" }).click()
  const dlg = page.getByRole("dialog")
  await dlg.locator("input").first().fill(title)
  await dlg.getByRole("combobox").first().click()
  await page.getByRole("option", { name: /Công nghệ thông tin/ }).click()
  await dlg.locator("input").last().fill("java, spring boot, mysql")          // kỹ năng yêu cầu
  await dlg.locator("textarea").nth(0).fill("Thành thạo Java, Spring Boot, MySQL; có kinh nghiệm REST API")
  await dlg.locator("textarea").nth(1).fill("Phát triển API bằng Java Spring Boot")
  await dlg.getByRole("button", { name: "Lưu" }).click()
  await expect(page.getByText(title)).toBeVisible()
}

async function logout(page: Page) {
  await page.locator('[data-slot="dropdown-menu-trigger"]').last().click()   // menu tài khoản (góc phải)
  await page.getByRole("menuitem", { name: "Đăng xuất" }).click()
  await expect(page).toHaveURL(/\/login/)
}

test("luồng tuyển dụng đầy đủ", async ({ page }) => {
  test.skip(!existsSync(CV_FILE), "thiếu data/processed (CV mẫu)")
  const recruiter = `ntd_${run}@example.com`
  let cvId = 0

  await test.step("nhà tuyển dụng đăng tin", async () => {
    await register(page, "recruiter", recruiter)
    await expect(page).toHaveURL(/\/recruiter$/)
    await page.getByRole("link", { name: "Tin tuyển dụng" }).click()
    await expect(page).toHaveTitle("Tin tuyển dụng · Tuyển dụng AI")   // tiêu đề tab theo trang
    await postJob(page, JOB_TITLE)
    await postJob(page, JOB2_TITLE)
    await logout(page)
  })

  await test.step("ứng viên tải CV và chờ phân tích", async () => {
    await register(page, "candidate", `uv_${run}@example.com`)
    await expect(page).toHaveURL(/\/candidate/)
    await page.getByRole("link", { name: "CV của tôi" }).click()
    await page.locator('input[type="file"]').setInputFiles(CV_FILE)
    await page.getByRole("button", { name: "Tải lên" }).click()
    await expect(page.getByText("Đã phân tích", { exact: true })).toBeVisible({ timeout: 90_000 })
    await expect(page.getByText(/Kỹ năng chuyên môn · \d+/)).toBeVisible()
  })

  await test.step("gợi ý việc làm và ứng tuyển", async () => {
    await page.getByRole("button", { name: "Gợi ý việc làm phù hợp" }).click()
    await expect(page.getByText("Việc làm phù hợp nhất")).toBeVisible()
    // tìm thêm trên trang khác: hộp thoại cho xem trước từ khóa sẽ gửi (chỉ mở, không bấm "Tìm ngay" -> không gọi trang ngoài)
    await page.getByRole("button", { name: "Tìm thêm trên trang khác" }).click()
    const ext = page.getByRole("dialog")
    await expect(ext.getByText(/Chỉ gửi các từ khóa trên/)).toBeVisible()
    await expect(ext.getByText(/Còn 3\/3 lượt hôm nay/)).toBeVisible()
    await page.keyboard.press("Escape")
    await expect(ext).toBeHidden()
    await page.goto("/jobs")
    await page.getByPlaceholder("Tìm theo chức danh, yêu cầu…").fill(JOB_TITLE)
    // thẻ của đúng tin (ô tìm kiếm chờ 300 ms mới lọc: không bấm nút "Ứng tuyển" đầu tiên của trang)
    const jobCard = page.locator('[data-slot="card"]').filter({ has: page.getByRole("link", { name: JOB_TITLE, exact: true }) })
    await jobCard.getByRole("button", { name: "Ứng tuyển", exact: true }).click()
    await page.getByRole("dialog").getByRole("combobox").click()
    await page.getByRole("option").first().click()
    await page.getByRole("button", { name: "Gửi hồ sơ" }).click()
    await expect(page.getByText(/Đã ứng tuyển · điểm phù hợp \d+%/)).toBeVisible()
    await jobCard.getByRole("button", { name: "Lưu tin" }).click()
    await page.getByRole("link", { name: "Việc đã lưu" }).click()
    await expect(page.getByRole("link", { name: JOB_TITLE })).toBeVisible()
    await page.getByRole("button", { name: "Bỏ lưu tin" }).click()
    await expect(page.getByText("Bạn chưa lưu tin nào")).toBeVisible()
    // trợ lý AI: môi trường kiểm thử không có khóa Claude API -> chế độ cơ bản (không tốn phí), trả lời từ kết quả thuật toán
    await page.goto("/chat")
    await page.getByRole("button", { name: "Tôi còn thiếu kỹ năng gì cho các việc làm được gợi ý?" }).click()
    await expect(page.getByText("Chế độ cơ bản · trả lời theo mẫu từ kết quả thuật toán")).toBeVisible()
    // cho phép NTD tìm thấy hồ sơ ẩn danh (mặc định tắt)
    await page.goto("/profile")
    await page.getByRole("checkbox", { name: /Cho phép nhà tuyển dụng tìm thấy hồ sơ/ }).check()
    await page.getByRole("button", { name: "Lưu thay đổi" }).click()
    await expect(page.getByText("Đã lưu hồ sơ")).toBeVisible()
    cvId = await page.evaluate(async () => {
      const r = await fetch("/api/cvs", { headers: { Authorization: `Bearer ${localStorage.getItem("tdai_token")}` } })
      return (await r.json())[0].id as number
    })
    await logout(page)
  })

  await test.step("nhà tuyển dụng xem ứng viên đã xếp hạng", async () => {
    await page.goto("/login")
    await page.getByLabel("Email").fill(recruiter)
    await page.getByLabel("Mật khẩu").fill("Passw0rd!")
    await page.getByRole("button", { name: "Đăng nhập" }).click()
    await expect(page.getByText("Tổng quan tuyển dụng")).toBeVisible()
    await page.getByRole("link", { name: "Tin tuyển dụng" }).click()
    await page.getByTestId("job-card").filter({ hasText: JOB_TITLE }).getByRole("link", { name: "Ứng viên", exact: true }).click()
    await expect(page.getByText(/#1 · Ứng viên/)).toBeVisible()
    await expect(page.getByText(/\d+%/).first()).toBeVisible()
    const dl = page.waitForEvent("download")
    await page.getByRole("button", { name: "Xuất CSV" }).click()             // xuất danh sách đã xếp hạng
    const file = await dl
    expect(file.suggestedFilename()).toMatch(/\.csv$/)
    const csv = readFileSync(await file.path(), "utf-8")
    expect(csv).toContain("Ứng viên ẩn danh #")
    expect(csv).not.toContain(`uv_${run}@example.com`)                         // chưa mời phỏng vấn -> chưa có email
  })

  await test.step("hồ sơ chi tiết: ẩn danh khi sàng lọc, hiện liên hệ khi mời phỏng vấn", async () => {
    await page.getByRole("link", { name: "Chi tiết" }).first().click()
    await expect(page.getByText("Vì sao có điểm này?")).toBeVisible()
    await expect(page.getByText("Nội dung CV (đã ẩn danh)")).toBeVisible()
    await expect(page.getByRole("button", { name: "Xác nhận đã nhận việc" })).toHaveCount(0)  // chỉ hiện bước hợp lệ
    await page.getByRole("button", { name: "Mời phỏng vấn" }).first().click()  // hẹn lịch -> chuyển sang "Phỏng vấn"
    const t = new Date(Date.now() + 2 * 86400_000)
    const local = new Date(t.getTime() - t.getTimezoneOffset() * 60000).toISOString().slice(0, 11) + "09:30"
    const dlg = page.getByRole("dialog")
    await dlg.getByLabel("Thời gian").fill(local)
    await dlg.getByLabel("Địa chỉ").fill("Phòng họp E2E tầng 3")
    await dlg.getByLabel(/Người phỏng vấn/).fill("Trưởng nhóm E2E")
    await dlg.getByRole("button", { name: "Gửi lịch hẹn" }).click()
    await expect(page.getByText(`uv_${run}@example.com`)).toBeVisible()
    await expect(page.getByText("Phòng họp E2E tầng 3").first()).toBeVisible()
    await expect(page.getByText(/Hẹn phỏng vấn vòng 1/)).toBeVisible()        // lịch sử hồ sơ
    // phòng phỏng vấn: các bước của người phỏng vấn (chuẩn bị: câu hỏi gợi ý, ghi chú nội bộ, nhắc ứng viên)
    await page.getByRole("link", { name: "Phòng phỏng vấn" }).first().click()
    await expect(page.getByText("Bộ câu hỏi gợi ý")).toBeVisible()
    await page.getByRole("checkbox", { name: "Đã hỏi" }).first().click()
    await expect(page.getByText(/1\/\d+ đã hỏi/)).toBeVisible()
    await page.getByPlaceholder(/Điểm cần hỏi thêm/).fill("Hỏi thêm về Spring Boot")
    await page.getByRole("button", { name: "Lưu ghi chú" }).click()
    await expect(page.getByText(/Đã lưu lúc/)).toBeVisible()
    await page.getByRole("button", { name: "Nhắc ứng viên" }).click()
    await expect(page.getByRole("button", { name: /Đã nhắc lúc/ })).toBeDisabled()
    await page.getByRole("button", { name: /Kết luận vòng/ }).click()
    await expect(page.getByText("Kết luận sau khi phỏng vấn xong.")).toBeVisible()  // chưa đến giờ thì chưa kết luận
    await page.getByRole("link", { name: "Báo cáo tuyển dụng" }).click()         // báo cáo: phễu dựng từ nhật ký hồ sơ
    await expect(page.getByText("Phễu chuyển đổi")).toBeVisible()
    await expect(page.getByText("1 được mời phỏng vấn")).toBeVisible()
    // tìm ứng viên tiềm năng cho tin thứ hai: chỉ bản ẩn danh, mời ứng tuyển
    await page.getByRole("link", { name: "Tin tuyển dụng" }).click()
    await page.getByTestId("job-card").filter({ hasText: JOB2_TITLE }).getByRole("link", { name: "Tìm ứng viên" }).click()
    const row = page.getByTestId("talent-list").locator("[data-slot=card]")
      .filter({ has: page.getByText(`Ứng viên ẩn danh · hồ sơ #${cvId}`, { exact: true }) })
    await expect(row).toBeVisible()
    await expect(page.getByTestId("talent-list")).not.toContainText(`uv_${run}@example.com`)
    await row.getByRole("button", { name: "Mời ứng tuyển" }).click()
    await page.getByRole("dialog").getByLabel(/Lời nhắn/).fill("Mời bạn ứng tuyển vị trí Java Spring E2E")
    await page.getByRole("dialog").getByRole("button", { name: "Gửi lời mời" }).click()
    await expect(row.getByText("Đã mời · chờ ứng viên")).toBeVisible()
    await logout(page)
  })

  await test.step("ứng viên thấy lịch phỏng vấn và xác nhận tham gia", async () => {
    await page.goto("/login")
    await page.getByLabel("Email").fill(`uv_${run}@example.com`)
    await page.getByLabel("Mật khẩu").fill("Passw0rd!")
    await page.getByRole("button", { name: "Đăng nhập" }).click()
    const todo = page.getByTestId("candidate-todo")                             // việc cần làm trên tổng quan
    await expect(todo.getByText(/Xác nhận lịch phỏng vấn .*Phòng họp E2E tầng 3/)).toBeVisible()
    await todo.getByRole("link", { name: /Xác nhận lịch phỏng vấn/ }).click()  // -> đúng hồ sơ trên trang Việc đã ứng tuyển
    await expect(page).toHaveURL(/\/applications\?focus=\d+/)
    await expect(page.getByText("Phòng họp E2E tầng 3", { exact: true })).toBeVisible()
    await expect(page.getByText("Người phỏng vấn: Trưởng nhóm E2E")).toBeVisible()
    await page.getByRole("button", { name: "Xác nhận tham gia" }).click()
    await expect(page.getByText("Đã xác nhận", { exact: true })).toBeVisible()
    await expect(page.getByText("Hỏi thêm về Spring Boot")).toHaveCount(0)      // ghi chú người phỏng vấn là nội bộ
  })

  await test.step("ứng viên nhận lời mời ứng tuyển và tự quyết định", async () => {
    await page.getByRole("link", { name: "Tổng quan" }).first().click()
    const todo = page.getByTestId("candidate-todo")
    await todo.getByRole("link", { name: new RegExp(`mời bạn ứng tuyển ${JOB2_TITLE}`) }).click()
    await expect(page.getByRole("heading", { name: JOB2_TITLE })).toBeVisible()
    const note = page.getByTestId("invitation-note")
    await expect(note.getByText("Mời bạn ứng tuyển vị trí Java Spring E2E")).toBeVisible()
    await note.getByRole("button", { name: "Không quan tâm" }).click()
    await expect(note).toHaveCount(0)
    await page.goto("/applications")
    await page.getByTestId("invitations").getByRole("button", { name: /Xem tất cả/ }).click()
    await expect(page.getByTestId("invitations").getByText("Bạn đã báo không quan tâm")).toBeVisible()
  })
})

test("phân quyền: ứng viên không vào được trang quản trị", async ({ page }) => {
  await register(page, "candidate", `uv2_${run}@example.com`)
  await expect(page).toHaveURL(/\/candidate/)
  await page.goto("/admin")
  await expect(page).not.toHaveURL(/\/admin/)
})

test("quản trị: xem thống kê, khóa và mở khóa tài khoản", async ({ page }) => {
  const email = `uv3_${run}@example.com`
  await register(page, "candidate", email)
  await expect(page).toHaveURL(/\/candidate/)
  await logout(page)

  const login = async (e: string, pw: string) => {
    await page.goto("/login")
    await page.getByLabel("Email").fill(e)
    await page.getByLabel("Mật khẩu").fill(pw)
    await page.getByRole("button", { name: "Đăng nhập" }).click()
  }
  // tài khoản admin tạo lúc khởi động từ ADMIN_EMAIL / ADMIN_PASSWORD (mặc định dev giống tests/backend)
  await login(process.env.E2E_ADMIN_EMAIL ?? "admin@example.com", process.env.E2E_ADMIN_PASSWORD ?? "Admin@12345")
  await expect(page.getByText("Thống kê hệ thống")).toBeVisible()
  await page.getByRole("link", { name: "Người dùng" }).click()
  const row = page.getByRole("row").filter({ hasText: email })
  await row.getByRole("button", { name: "Khóa" }).click()
  await expect(row.getByText("Đã khóa")).toBeVisible()
  await logout(page)

  await login(email, "Passw0rd!")
  await expect(page.getByText("Tài khoản đã bị khóa")).toBeVisible()

  await login(process.env.E2E_ADMIN_EMAIL ?? "admin@example.com", process.env.E2E_ADMIN_PASSWORD ?? "Admin@12345")
  await page.getByRole("link", { name: "Người dùng" }).click()
  await page.getByRole("row").filter({ hasText: email }).getByRole("button", { name: "Mở khóa" }).click()
  await expect(page.getByRole("row").filter({ hasText: email }).getByText("Hoạt động")).toBeVisible()
})

test("ứng viên mở trợ lý AI từ nút nổi", async ({ page }) => {
  await register(page, "candidate", `uv4_${run}@example.com`)
  await expect(page).toHaveURL(/\/candidate/)
  await page.getByRole("button", { name: "Mở trợ lý AI" }).click()
  const chat = page.getByRole("dialog", { name: "Trợ lý AI" })
  await expect(chat.getByText("Hãy tải lên một CV")).toBeVisible()          // chưa có CV -> hướng dẫn tải lên
  await chat.getByRole("link", { name: "Tải CV lên" }).click()
  await expect(page).toHaveURL(/\/cvs/)
  await expect(chat).toBeHidden()                                          // bấm link -> khung tự đóng
  await page.getByRole("button", { name: "Mở trợ lý AI" }).click()
  await chat.getByRole("link", { name: "Mở toàn trang" }).click()
  await expect(page).toHaveURL(/\/chat$/)
  await expect(page.getByRole("button", { name: /trợ lý AI/ })).toHaveCount(0) // trang /chat không hiện nút nổi
})

test("ứng viên tải dữ liệu của mình và tự xóa tài khoản", async ({ page }) => {
  const email = `uv5_${run}@example.com`
  await register(page, "candidate", email)
  await expect(page).toHaveURL(/\/candidate/)
  await page.goto("/profile")
  const dl = page.waitForEvent("download")
  await page.getByRole("button", { name: /Tải dữ liệu của tôi/ }).click()
  const data = JSON.parse(readFileSync(await (await dl).path(), "utf-8"))
  expect(data.account.email).toBe(email)
  expect(data.account.consent_at).toBeTruthy()
  await page.getByRole("button", { name: "Xóa tài khoản" }).click()
  const dlg = page.getByRole("dialog")
  await dlg.getByLabel("Mật khẩu").fill("Passw0rd!")
  await dlg.getByRole("button", { name: "Xóa tài khoản" }).click()
  await expect(page).toHaveURL(/\/$/)
  await page.goto("/login")
  await page.getByLabel("Email").fill(email)
  await page.getByLabel("Mật khẩu").fill("Passw0rd!")
  await page.getByRole("button", { name: "Đăng nhập" }).click()
  await expect(page.getByText("Sai email hoặc mật khẩu")).toBeVisible()
})
