import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import { api } from "@/lib/api"

const SUGGESTIONS = [
  "Vì sao việc làm đầu tiên được gợi ý phù hợp với tôi?",
  "Tôi còn thiếu kỹ năng gì cho các việc làm được gợi ý?",
  "CV của tôi nên cải thiện phần nào?",
  "Nhóm ngành nào hợp với tôi nhất?",
]

// Chatbot hỗ trợ ứng viên: hỏi đáp về CV và việc làm đã được gợi ý (LLM chỉ diễn giải kết quả của thuật toán)
export function ChatPage() {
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
    onError: (e) => toast.error(e.message),
  })
  const clear = useMutation({
    mutationFn: () => api.chatClear(active!),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["chat", active] }),
  })
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }) }, [hist.data, send.isPending])

  if (cvs.isSuccess && ready.length === 0)
    return <p className="text-muted-foreground">Hãy tải lên một CV và chờ phân tích xong để trò chuyện với trợ lý.</p>

  const submit = (m: string) => { if (m.trim() && !send.isPending) send.mutate(m.trim()) }
  const msgs = hist.data ?? []
  return (
    <Card className="flex h-[calc(100vh-8rem)] flex-col">
      <CardHeader className="flex items-start justify-between gap-4">
        <div className="grid gap-1">
          <CardTitle>Trợ lý AI</CardTitle>
          <CardDescription>Hỏi về CV của bạn và các việc làm được gợi ý. Điểm phù hợp do thuật toán của hệ thống tính; trợ lý chỉ giải thích. Thông tin cá nhân được ẩn danh trước khi gửi đi.</CardDescription>
        </div>
        <div className="flex gap-2">
          <Select items={Object.fromEntries(ready.map((c) => [String(c.id), c.filename]))} value={active != null ? String(active) : ""} onValueChange={(v) => v && setCvId(Number(v))}>
            <SelectTrigger className="w-56"><SelectValue placeholder="Chọn CV" /></SelectTrigger>
            <SelectContent>{ready.map((c) => <SelectItem key={c.id} value={String(c.id)}>{c.filename}</SelectItem>)}</SelectContent>
          </Select>
          <Button variant="outline" disabled={!msgs.length || clear.isPending} onClick={() => clear.mutate()}>Xóa hội thoại</Button>
        </div>
      </CardHeader>
      <CardContent className="flex min-h-0 flex-1 flex-col gap-3">
        <div className="flex-1 space-y-3 overflow-y-auto rounded-md border p-3">
          {msgs.length === 0 && !send.isPending && (
            <div className="grid gap-2">
              <p className="text-sm text-muted-foreground">Gợi ý câu hỏi:</p>
              {SUGGESTIONS.map((s) => (
                <Button key={s} variant="secondary" className="h-auto justify-start whitespace-normal text-left" onClick={() => submit(s)}>{s}</Button>
              ))}
            </div>
          )}
          {msgs.map((m) => (
            <div key={m.id} className={m.role === "user" ? "flex justify-end" : "flex justify-start"}>
              <div className={`max-w-[80%] whitespace-pre-wrap rounded-lg px-3 py-2 text-sm ${m.role === "user" ? "bg-primary text-primary-foreground" : "bg-muted"}`}>
                {m.content}
              </div>
            </div>
          ))}
          {send.isPending && <p className="text-sm text-muted-foreground">Trợ lý đang trả lời…</p>}
          <div ref={endRef} />
        </div>
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); submit(text) }}>
          <Textarea value={text} maxLength={2000} rows={2} placeholder="Nhập câu hỏi…" className="resize-none"
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(text) } }} />
          <Button type="submit" disabled={!text.trim() || send.isPending || active == null}>Gửi</Button>
        </form>
      </CardContent>
    </Card>
  )
}
