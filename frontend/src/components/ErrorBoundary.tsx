// Lưới an toàn khi một trang gặp lỗi lúc hiển thị: thay vì trắng cả ứng dụng, hiện thông báo + nút tải lại.
// Lỗi hay gặp nhất: sau khi cập nhật phiên bản, trang đang mở trỏ tới gói mã cũ đã bị thay -> tự tải lại trang một lần.
import { Component, type ReactNode } from "react"
import { RotateCcw, TriangleAlert } from "lucide-react"

import { Button, buttonVariants } from "@/components/ui/button"

const RELOAD_AT = "tdai_chunk_reload_at"
const isChunkError = (e: Error) =>
  /dynamically imported module|Importing a module script failed|Failed to fetch dynamically|Loading chunk/i.test(e.message)

export class ErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state: { error: Error | null } = { error: null }

  static getDerivedStateFromError(error: Error) {
    return { error }
  }

  componentDidCatch(error: Error) {
    const last = Number(sessionStorage.getItem(RELOAD_AT) ?? 0)
    if (isChunkError(error) && Date.now() - last > 60_000) {  // chỉ tự tải lại một lần mỗi phút, tránh vòng lặp
      sessionStorage.setItem(RELOAD_AT, String(Date.now()))
      window.location.reload()
    }
  }

  render() {
    const { error } = this.state
    if (!error) return this.props.children
    const chunk = isChunkError(error)
    return (
      <div role="alert" className="mx-auto grid max-w-md justify-items-center gap-3 py-20 text-center">
        <span className="grid size-12 place-items-center rounded-full bg-amber-50 text-amber-600"><TriangleAlert className="size-6" /></span>
        <h2 className="text-lg font-semibold">{chunk ? "Hệ thống vừa được cập nhật" : "Trang này gặp lỗi khi hiển thị"}</h2>
        <p className="text-sm text-muted-foreground">
          {chunk ? "Hãy tải lại trang để dùng phiên bản mới." : "Dữ liệu của bạn không bị ảnh hưởng. Hãy tải lại trang hoặc quay về trang chủ."}
        </p>
        <div className="flex gap-2">
          <Button onClick={() => window.location.reload()}><RotateCcw />Tải lại trang</Button>
          <a href="/" className={buttonVariants({ variant: "outline" })}>Về trang chủ</a>
        </div>
      </div>
    )
  }
}
