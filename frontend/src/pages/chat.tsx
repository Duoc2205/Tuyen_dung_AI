import { Bot, CircleAlert, Maximize2, Send, Trash2, X } from "lucide-react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useRef, useState } from "react"
import { Link } from "react-router-dom"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import { api } from "@/lib/api"
import { cn } from "@/lib/utils"

// chỉ hiển thị **đậm** (an toàn: không dùng innerHTML)
function RichText({ text }: { text: string }) {
  return <>{text.split(/\*\*(.+?)\*\*/g).map((s, i) => (i % 2 ? <strong key={i}>{s}</strong> : s))}</>
}

const SUGGESTIONS = [
  "Vì sao việc làm đầu tiên được gợi ý phù hợp với tôi?",
  "Tôi còn thiếu kỹ năng gì cho các việc làm được gợi ý?",
  "CV của tôi nên cải thiện phần nào?",
  "Nhóm ngành nào hợp với tôi nhất?",
]

// Trang trợ lý đầy đủ
export function ChatPage() {
  return <ChatPanel className="h-[calc(100vh-8rem)]" />
}

// Khung chat dùng chung cho trang /chat và cửa sổ nổi (compact).
// Chatbot hỗ trợ ứng viên: hỏi đáp về CV và việc làm đã được gợi ý (LLM chỉ diễn giải kết quả của thuật toán)
export function ChatPanel({ compact = false, onClose, className }: { compact?: boolean; onClose?: () => void; className?: string }) {
  const qc = useQueryClient()
  const cvs = useQuery({ queryKey: ["cvs"], queryFn: api.myCVs })
  const ready = cvs.data?.filter((c) => c.parse_status === "done") ?? []
  const [cvId, setCvId] = useState<number | null>(null)
  const active = cvId ?? ready[0]?.id ?? null
  const [text, setText] = useState("")
  const endRef = useRef<HTMLDivElement>(null)

  const hist = useQuery({ queryKey: ["chat", active], queryFn: () => api.chatHistory(active!), enabled: active != null })
  const send = useMutation({
    mutationFn: (m: string) => api.chatSend(active!, m),
    onSuccess: () => { setText(""); qc.invalidateQueries({ queryKey: ["chat", active] }) },
  })
  const clear = useMutation({
    mutationFn: () => api.chatClear(active!),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["chat", active] }),
  })
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }) }, [hist.data, send.isPending, send.isError])

  const submit = (m: string) => { if (m.trim() && !send.isPending && active != null) send.mutate(m.trim()) }
  const msgs = hist.data ?? []
  const noCV = cvs.isSuccess && ready.length === 0

  const cvSelect = ready.length > 1 && (
    <Select items={Object.fromEntries(ready.map((c) => [String(c.id), c.filename]))} value={active != null ? String(active) : ""} onValueChange={(v) => v && setCvId(Number(v))}>
      <SelectTrigger className={cn("min-w-0", compact ? "h-8 w-full text-xs" : "w-56")}><SelectValue placeholder="Chọn CV" /></SelectTrigger>
      <SelectContent>{ready.map((c) => <SelectItem key={c.id} value={String(c.id)}>{c.filename}</SelectItem>)}</SelectContent>
    </Select>
  )

  const body = noCV ? (
    <div className="grid flex-1 place-content-center gap-3 p-6 text-center text-sm text-muted-foreground">
      <p>Hãy tải lên một CV và chờ phân tích xong để trò chuyện với trợ lý.</p>
      <Link to="/cvs" onClick={onClose} className="font-medium text-primary hover:underline">Tải CV lên</Link>
    </div>
  ) : (
    <>
      <div className={cn("flex-1 space-y-3 overflow-y-auto", compact ? "px-3 py-3" : "rounded-md border p-3")}>
        {msgs.length === 0 && !send.isPending && (
          <div className="grid gap-2">
            <p className="text-sm text-muted-foreground">Gợi ý câu hỏi:</p>
            {SUGGESTIONS.map((s) => (
              <Button key={s} variant="secondary" size={compact ? "sm" : "default"} className="h-auto justify-start whitespace-normal py-2 text-left" onClick={() => submit(s)}>{s}</Button>
            ))}
          </div>
        )}
        {msgs.map((m) => (
          <div key={m.id} className={m.role === "user" ? "flex justify-end" : "flex justify-start"}>
            <div className={`max-w-[85%] whitespace-pre-wrap rounded-lg px-3 py-2 text-sm ${m.role === "user" ? "bg-primary text-primary-foreground" : "bg-muted"}`}>
              {m.role === "assistant" ? <RichText text={m.content} /> : m.content}
              {m.source === "rule" && (
                <span className="mt-1.5 block border-t border-foreground/10 pt-1 text-[11px] text-muted-foreground"
                  title="Chưa cấu hình mô hình ngôn ngữ: câu trả lời được ghép theo mẫu từ kết quả thuật toán">
                  Chế độ cơ bản · trả lời theo mẫu từ kết quả thuật toán
                </span>
              )}
            </div>
          </div>
        ))}
        {send.isPending && (
          <div className="flex justify-start"><div className="flex gap-1 rounded-lg bg-muted px-3 py-3">
            {[0, 150, 300].map((d) => <span key={d} className="size-1.5 animate-bounce rounded-full bg-muted-foreground/60" style={{ animationDelay: `${d}ms` }} />)}
          </div></div>
        )}
        {send.isError && !send.isPending && (
          <div className="flex justify-start"><div className="flex max-w-[85%] items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm text-destructive">
            <CircleAlert className="mt-0.5 size-4 shrink-0" /><span>{send.error.message}</span>
          </div></div>
        )}
        <div ref={endRef} />
      </div>
      <form className={cn("flex items-end gap-2", compact && "border-t p-3")} onSubmit={(e) => { e.preventDefault(); submit(text) }}>
        <Textarea value={text} maxLength={2000} rows={compact ? 1 : 2} placeholder="Nhập câu hỏi…" className="max-h-32 min-h-9 resize-none"
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(text) } }} />
        <Button type="submit" size={compact ? "icon" : "default"} aria-label="Gửi" disabled={!text.trim() || send.isPending || active == null}>
          {compact ? <Send /> : "Gửi"}
        </Button>
      </form>
    </>
  )

  if (compact)
    return (
      <div className={cn("flex flex-col overflow-hidden rounded-xl border bg-background shadow-2xl", className)}>
        <div className="flex items-center gap-2 bg-primary px-3 py-2.5 text-primary-foreground">
          <Bot className="size-5 shrink-0" />
          <div className="min-w-0 flex-1">
            <p className="text-sm font-semibold leading-tight">Trợ lý AI</p>
            <p className="truncate text-xs opacity-80">Giải thích CV và việc làm được gợi ý</p>
          </div>
          <Button variant="ghost" size="icon-sm" className="text-primary-foreground hover:bg-white/15 hover:text-primary-foreground" aria-label="Xóa hội thoại" title="Xóa hội thoại"
            disabled={!msgs.length || clear.isPending} onClick={() => clear.mutate()}><Trash2 /></Button>
          <Link to="/chat" onClick={onClose} aria-label="Mở toàn trang" title="Mở toàn trang" className="grid size-7 place-content-center rounded-md hover:bg-white/15"><Maximize2 className="size-4" /></Link>
          <Button variant="ghost" size="icon-sm" className="text-primary-foreground hover:bg-white/15 hover:text-primary-foreground" aria-label="Đóng" onClick={onClose}><X /></Button>
        </div>
        {cvSelect && <div className="border-b px-3 py-2">{cvSelect}</div>}
        {body}
        <p className="border-t bg-muted/40 px-3 py-1.5 text-center text-[11px] text-muted-foreground">Điểm do thuật toán tính · AI chỉ giải thích · đã ẩn danh</p>
      </div>
    )

  return (
    <Card className={cn("flex flex-col", className)}>
      <CardHeader className="flex items-start justify-between gap-4">
        <div className="grid gap-1">
          <CardTitle>Trợ lý AI</CardTitle>
          <CardDescription>Hỏi về CV của bạn và các việc làm được gợi ý. Điểm phù hợp do thuật toán của hệ thống tính; trợ lý chỉ giải thích. Thông tin cá nhân được ẩn danh trước khi gửi đi.</CardDescription>
        </div>
        <div className="flex gap-2">
          {cvSelect}
          <Button variant="outline" disabled={!msgs.length || clear.isPending} onClick={() => clear.mutate()}>Xóa hội thoại</Button>
        </div>
      </CardHeader>
      <CardContent className="flex min-h-0 flex-1 flex-col gap-3">{body}</CardContent>
    </Card>
  )
}
