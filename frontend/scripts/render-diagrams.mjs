// Xuất docs/diagrams/*.drawio -> docs/diagrams/png/*.png bằng bộ hiển thị chính thức của draw.io (viewer-static).
// Chỉ tải thư viện hiển thị từ viewer.diagrams.net; nội dung sơ đồ được vẽ trong trình duyệt cục bộ, không gửi đi đâu.
//   cd frontend && node scripts/render-diagrams.mjs
import { chromium } from "@playwright/test"
import { mkdirSync, readdirSync, readFileSync } from "node:fs"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

const dir = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "docs", "diagrams")
const out = join(dir, "png")
mkdirSync(out, { recursive: true })
const files = readdirSync(dir).filter((f) => f.endsWith(".drawio")).sort()
const items = files.map((f) => [f.replace(".drawio", ""), readFileSync(join(dir, f), "utf8")])

const browser = await chromium.launch()
const page = await browser.newPage({ deviceScaleFactor: 2, viewport: { width: 1700, height: 1200 } })
for (const [name, xml] of items) {  // mỗi sơ đồ một lần nạp trang: bộ hiển thị thay thế phần tử gốc nên không định vị được khi vẽ chung
  await page.setContent("<!doctype html><html><body style='margin:0;background:#fff'></body></html>")
  await page.evaluate((xml) => {
    const d = document.createElement("div")
    d.className = "mxgraph"
    d.setAttribute("data-mxgraph", JSON.stringify({ xml, border: 20 }))
    document.body.append(d)
  }, xml)
  await page.addScriptTag({ url: "https://viewer.diagrams.net/js/viewer-static.min.js" })
  await page.waitForTimeout(1500)
  if (!(await page.locator("svg").count())) await page.evaluate(() => window.GraphViewer?.processElements())
  await page.locator("svg").first().waitFor({ timeout: 30000 })
  await page.waitForTimeout(500)
  await page.locator("svg").first().screenshot({ path: join(out, name + ".png") })
  console.log("->", join("docs/diagrams/png", name + ".png"))
}
await browser.close()
