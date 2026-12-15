// Nút trợ lý AI nổi ở góc phải dưới cho ứng viên: bấm để mở khung chat nhỏ, giữ nguyên khi chuyển trang.
import { Bot, X } from "lucide-react"
import { Suspense, lazy, useEffect, useState } from "react"
import { useLocation } from "react-router-dom"

import { Loading } from "@/components/common"
import { cn } from "@/lib/utils"

// Mã khung chat chỉ tải khi người dùng mở lần đầu
const ChatPanel = lazy(() => import("@/pages/chat").then((m) => ({ default: m.ChatPanel })))

const OPEN_EVENT = "tdai:open-chat"
// Mở khung chat từ chỗ khác trong giao diện (vd. thẻ gợi ý trên trang tổng quan)
export const openChat = () => window.dispatchEvent(new Event(OPEN_EVENT))

export function ChatWidget() {
  const [open, setOpen] = useState(false)
  const [opened, setOpened] = useState(false) // đã mở ít nhất một lần -> giữ khung trong DOM để không mất nội dung đang gõ
  const { pathname } = useLocation()
  useEffect(() => {
    const h = () => { setOpen(true); setOpened(true) }
    window.addEventListener(OPEN_EVENT, h)
    return () => window.removeEventListener(OPEN_EVENT, h)
  }, [])
  if (pathname === "/chat") return null

  const toggle = () => { setOpen((o) => !o); setOpened(true) }
  return (
    <>
      {opened && (
        <div className={cn(
          "fixed z-50 transition-all duration-200",
          "inset-x-3 bottom-20 h-[min(560px,calc(100dvh-7rem))] sm:inset-x-auto sm:right-6 sm:bottom-24 sm:w-[380px]",
          open ? "translate-y-0 opacity-100" : "pointer-events-none invisible translate-y-3 opacity-0",
        )} inert={!open} role="dialog" aria-label="Trợ lý AI">
          <Suspense fallback={<div className="h-full rounded-xl border bg-background shadow-2xl"><Loading /></div>}>
            <ChatPanel compact className="h-full" onClose={() => setOpen(false)} />
          </Suspense>
        </div>
      )}
      <button type="button" onClick={toggle} aria-label={open ? "Đóng trợ lý AI" : "Mở trợ lý AI"} title="Trợ lý AI"
        className="group fixed right-4 bottom-4 z-50 grid size-14 place-content-center rounded-full bg-primary text-primary-foreground shadow-lg ring-4 ring-primary/15 transition hover:scale-105 hover:shadow-xl sm:right-6 sm:bottom-6">
        {open ? <X className="size-6" /> : <Bot className="size-6" />}
        {!open && !opened && (
          <span className="pointer-events-none absolute right-16 hidden whitespace-nowrap rounded-lg bg-foreground px-3 py-1.5 text-xs text-background shadow group-hover:block">
            Hỏi trợ lý AI về CV của bạn
          </span>
        )}
      </button>
    </>
  )
}
