import {
  Bot, Calculator, Check, CircleAlert, Copy, FileText, GraduationCap, Lightbulb, Maximize2, MessageCircleQuestion, SendHorizontal,
  ShieldCheck, Sparkles, Target, Trash2, Wrench, X, type LucideIcon,
} from "lucide-react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useRef, useState, type ReactNode } from "react"
import { Link } from "react-router-dom"

import { ScoreRing, categoryIcon } from "@/components/common"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import { api, type CV, type ChatMsg } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { EDU_LABEL, categoryName, months, pct } from "@/lib/labels"
import { cn } from "@/lib/utils"

// chỉ hiển thị **đậm** (an toàn: không dùng innerHTML)
function Inline({ text }: { text: string }) {
  return <>{text.split(/\*\*(.+?)\*\*/g).map((s, i) => (i % 2 ? <strong key={i} className="font-semibold">{s}</strong> : s))}</>
}

// Markdown tối giản cho câu trả lời: đoạn văn, danh sách "- " / "• " và "1. ", chữ đậm
function Markdown({ text }: { text: string }) {
  const blocks: ReactNode[] = []
  let list: { ordered: boolean; items: string[] } | null = null
  const flush = () => {
    if (!list) return
    const L = list.ordered ? "ol" : "ul"
    blocks.push(
      <L key={blocks.length} className={cn("grid gap-1 pl-5", list.ordered ? "list-decimal" : "list-disc marker:text-primary/60")}>
        {list.items.map((t, i) => <li key={i} className="pl-0.5"><Inline text={t} /></li>)}
      </L>,
    )
    list = null
  }
  for (const raw of text.split("\n")) {
    const line = raw.trim()
    const ul = line.match(/^[-•]\s+(.*)$/), ol = line.match(/^\d+\.\s+(.*)$/)
    if (ul || ol) {
      const ordered = !!ol
      if (list && list.ordered !== ordered) flush()
      list ??= { ordered, items: [] }
      list.items.push((ul ?? ol)![1])
    } else {
      flush()
      if (line) blocks.push(<p key={blocks.length}><Inline text={line} /></p>)
    }
  }
  flush()
  return <div className="grid gap-2">{blocks}</div>
}

const SUGGESTIONS: { icon: LucideIcon; text: string }[] = [
  { icon: Target, text: "Vì sao việc làm đầu tiên được gợi ý phù hợp với tôi?" },
  { icon: Wrench, text: "Tôi còn thiếu kỹ năng gì cho các việc làm được gợi ý?" },
  { icon: FileText, text: "CV của tôi nên cải thiện phần nào?" },
  { icon: Lightbulb, text: "Nhóm ngành nào hợp với tôi nhất?" },
]
const FOLLOW_UPS = ["Việc làm nào phù hợp với tôi nhất?", "Có việc freelance nào hợp với tôi không?", "Tôi còn thiếu kỹ năng gì?", "Nhóm ngành nào hợp với tôi?", "CV nên cải thiện phần nào?"]

const time = (iso: string) => new Date(iso).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })

function BotAvatar({ size = "md" }: { size?: "sm" | "md" | "lg" }) {
  return (
    <span className={cn("grid shrink-0 place-items-center rounded-full bg-gradient-to-br from-primary to-violet-500 text-white shadow-sm",
      { sm: "size-7", md: "size-8", lg: "size-14" }[size])}>
      <Sparkles className={size === "lg" ? "size-7" : "size-4"} />
    </span>
  )
}

function CopyButton({ text }: { text: string }) {
  const [done, setDone] = useState(false)
  return (
    <button type="button" aria-label="Sao chép câu trả lời" title="Sao chép"
      className="rounded p-1 text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100 hover:bg-muted hover:text-foreground focus-visible:opacity-100"
      onClick={() => navigator.clipboard?.writeText(text.replace(/\*\*/g, "")).then(() => { setDone(true); setTimeout(() => setDone(false), 1500) })}>
      {done ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
    </button>
  )
}

function Message({ m, initial }: { m: ChatMsg; initial: string }) {
  if (m.role === "user")
    return (
      <div className="flex justify-end gap-2">
        <div className="grid max-w-[85%] justify-items-end gap-1">
          <div className="rounded-2xl rounded-br-md bg-primary px-3.5 py-2 text-sm whitespace-pre-wrap text-primary-foreground shadow-sm">{m.content}</div>
          <span className="px-1 text-[11px] text-muted-foreground">{time(m.created_at)}</span>
        </div>
        <span className="grid size-8 shrink-0 place-items-center rounded-full bg-muted text-xs font-semibold">{initial}</span>
      </div>
    )
  return (
    <div className="group flex gap-2">
      <BotAvatar />
      <div className="grid max-w-[85%] gap-1">
        <div className="rounded-2xl rounded-tl-md border bg-background px-3.5 py-2.5 text-sm leading-relaxed shadow-xs"><Markdown text={m.content} /></div>
        <div className="flex flex-wrap items-center gap-2 px-1 text-[11px] text-muted-foreground">
          <span>{time(m.created_at)}</span>
          {m.source === "rule" && (
            <span className="rounded-full bg-muted px-2 py-0.5" title="Chưa cấu hình mô hình ngôn ngữ: câu trả lời được ghép theo mẫu từ kết quả thuật toán">
              Chế độ cơ bản · trả lời theo mẫu từ kết quả thuật toán
            </span>
          )}
          {m.source === "llm" && <span className="rounded-full bg-violet-50 px-2 py-0.5 text-violet-700">AI diễn giải kết quả thuật toán</span>}
          <CopyButton text={m.content} />
        </div>
      </div>
    </div>
  )
}

function Typing() {
  return (
    <div className="flex gap-2">
      <BotAvatar />
      <div className="flex items-center gap-1 rounded-2xl rounded-tl-md border bg-background px-4 py-3">
        {[0, 150, 300].map((d) => <span key={d} className="size-1.5 animate-bounce rounded-full bg-primary/60" style={{ animationDelay: `${d}ms` }} />)}
      </div>
    </div>
  )
}

// Trang trợ lý đầy đủ
export function ChatPage() {
  return <ChatPanel className="h-[calc(100dvh-8rem)] min-h-[520px]" />
}

// Khung chat dùng chung cho trang /chat và cửa sổ nổi (compact).
// Chatbot hỗ trợ ứng viên: hỏi đáp về CV và việc làm đã được gợi ý (LLM chỉ diễn giải kết quả của thuật toán)
export function ChatPanel({ compact = false, onClose, className }: { compact?: boolean; onClose?: () => void; className?: string }) {
  const qc = useQueryClient()
  const { user } = useAuth()
  const cvs = useQuery({ queryKey: ["cvs"], queryFn: api.myCVs })
  const ready = cvs.data?.filter((c) => c.parse_status === "done") ?? []
  const [cvId, setCvId] = useState<number | null>(null)
  const active = cvId ?? ready[0]?.id ?? null
  const cv = ready.find((c) => c.id === active)
  const [text, setText] = useState("")
  const endRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  const hist = useQuery({ queryKey: ["chat", active], queryFn: () => api.chatHistory(active!), enabled: active != null })
  const send = useMutation({
    mutationFn: (m: string) => api.chatSend(active!, m),
    onSuccess: () => { setText(""); qc.invalidateQueries({ queryKey: ["chat", active] }) },
  })
  const clear = useMutation({
    mutationFn: () => api.chatClear(active!),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["chat", active] }),
  })
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }) }, [hist.data, send.isPending, send.isError])

  const submit = (m: string) => { if (m.trim() && !send.isPending && active != null) send.mutate(m.trim()) }
  const msgs = hist.data ?? []
  const noCV = cvs.isSuccess && ready.length === 0
  const initial = (user?.full_name.trim().split(/\s+/).pop()?.[0] ?? "B").toUpperCase()

  const cvSelect = ready.length > 1 && (
    <Select items={Object.fromEntries(ready.map((c) => [String(c.id), c.filename]))} value={active != null ? String(active) : ""} onValueChange={(v) => v && setCvId(Number(v))}>
      <SelectTrigger className={cn("min-w-0", compact ? "h-8 w-full text-xs" : "w-full")}><SelectValue placeholder="Chọn CV" /></SelectTrigger>
      <SelectContent>{ready.map((c) => <SelectItem key={c.id} value={String(c.id)}>{c.filename}</SelectItem>)}</SelectContent>
    </Select>
  )

  const welcome = (
    <div className={cn("grid content-center justify-items-center gap-4 text-center", compact ? "py-2" : "min-h-full py-6")}>
      <BotAvatar size="lg" />
      <div className="grid gap-1">
        <p className="font-semibold">Xin chào{user ? `, ${user.full_name.split(/\s+/).pop()}` : ""}! Mình là trợ lý tuyển dụng.</p>
        <p className="max-w-md text-sm text-muted-foreground">Mình giải thích CV của bạn và các việc làm hệ thống đã gợi ý. Bạn có thể bắt đầu với một câu hỏi:</p>
      </div>
      <div className={cn("grid w-full gap-2", !compact && "max-w-2xl sm:grid-cols-2")}>
        {SUGGESTIONS.map(({ icon: Icon, text: s }) => (
          <button key={s} type="button" onClick={() => submit(s)}
            className="flex items-start gap-3 rounded-xl border bg-background p-3 text-left text-sm transition-colors hover:border-primary/50 hover:bg-primary/5">
            <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary"><Icon className="size-4" /></span>
            <span className="pt-1.5 leading-snug">{s}</span>
          </button>
        ))}
      </div>
    </div>
  )

  const body = noCV ? (
    <div className="grid flex-1 place-content-center justify-items-center gap-3 p-6 text-center text-sm text-muted-foreground">
      <span className="grid size-14 place-items-center rounded-full bg-muted"><FileText className="size-6" /></span>
      <p>Hãy tải lên một CV và chờ phân tích xong để trò chuyện với trợ lý.</p>
      <Link to="/cvs" onClick={onClose} className="font-medium text-primary hover:underline">Tải CV lên</Link>
    </div>
  ) : (
    <>
      <div className={cn("flex-1 overflow-y-auto bg-muted/30", compact ? "px-3 py-3" : "px-4 py-5 md:px-6")}>
        <div className={cn("grid gap-4", !compact && "mx-auto max-w-3xl")}>
          {msgs.length === 0 && !send.isPending && welcome}
          {msgs.map((m) => <Message key={m.id} m={m} initial={initial} />)}
          {send.isPending && (
            <>
              <div className="flex justify-end"><div className="max-w-[85%] rounded-2xl rounded-br-md bg-primary/70 px-3.5 py-2 text-sm text-primary-foreground">{send.variables}</div></div>
              <Typing />
            </>
          )}
          {send.isError && !send.isPending && (
            <div className="flex max-w-[85%] items-start gap-2 rounded-xl border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm text-destructive">
              <CircleAlert className="mt-0.5 size-4 shrink-0" /><span>{send.error.message}</span>
            </div>
          )}
          <div ref={endRef} />
        </div>
      </div>
      <div className={cn("grid gap-2 border-t bg-background", compact ? "p-3" : "px-4 py-3 md:px-6")}>
        {msgs.length > 0 && (
          <div className={cn("flex gap-1.5 overflow-x-auto pb-0.5", !compact && "mx-auto w-full max-w-3xl")}>
            {FOLLOW_UPS.map((s) => (
              <button key={s} type="button" disabled={send.isPending} onClick={() => submit(s)}
                className="shrink-0 rounded-full border bg-background px-3 py-1 text-xs text-muted-foreground transition-colors hover:border-primary/50 hover:text-foreground disabled:opacity-50">
                {s}
              </button>
            ))}
          </div>
        )}
        <form className={cn("flex items-end gap-2 rounded-2xl border bg-background p-1.5 pl-3 shadow-xs focus-within:border-primary/60 focus-within:ring-3 focus-within:ring-primary/10",
          !compact && "mx-auto w-full max-w-3xl")} onSubmit={(e) => { e.preventDefault(); submit(text) }}>
          <Textarea ref={inputRef} value={text} maxLength={2000} rows={1} placeholder="Hỏi về CV hoặc việc làm…"
            className="max-h-32 min-h-9 resize-none border-0 bg-transparent px-0 shadow-none focus-visible:ring-0 dark:bg-transparent"
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(text) } }} />
          <Button type="submit" size="icon" className="shrink-0 rounded-xl" aria-label="Gửi" disabled={!text.trim() || send.isPending || active == null}>
            <SendHorizontal />
          </Button>
        </form>
        {!compact && (
          <p className="mx-auto flex w-full max-w-3xl justify-between gap-2 text-[11px] text-muted-foreground">
            <span>Enter để gửi · Shift + Enter để xuống dòng</span><span className="tabular-nums">{text.length}/2000</span>
          </p>
        )}
      </div>
    </>
  )

  if (compact)
    return (
      <div className={cn("flex flex-col overflow-hidden rounded-2xl border bg-background shadow-2xl", className)}>
        <div className="flex items-center gap-2.5 bg-gradient-to-r from-primary to-violet-600 px-3 py-2.5 text-white">
          <span className="grid size-8 shrink-0 place-items-center rounded-full bg-white/20"><Sparkles className="size-4" /></span>
          <div className="min-w-0 flex-1">
            <p className="text-sm font-semibold leading-tight">Trợ lý AI</p>
            <p className="flex items-center gap-1 truncate text-xs opacity-85"><span className="size-1.5 rounded-full bg-emerald-300" />Giải thích CV và việc làm được gợi ý</p>
          </div>
          <Button variant="ghost" size="icon-sm" className="text-white hover:bg-white/15 hover:text-white" aria-label="Xóa hội thoại" title="Xóa hội thoại"
            disabled={!msgs.length || clear.isPending} onClick={() => clear.mutate()}><Trash2 /></Button>
          <Link to="/chat" onClick={onClose} aria-label="Mở toàn trang" title="Mở toàn trang" className="grid size-7 place-content-center rounded-md hover:bg-white/15"><Maximize2 className="size-4" /></Link>
          <Button variant="ghost" size="icon-sm" className="text-white hover:bg-white/15 hover:text-white" aria-label="Đóng" onClick={onClose}><X /></Button>
        </div>
        {cvSelect && <div className="border-b px-3 py-2">{cvSelect}</div>}
        {body}
        <p className="flex items-center justify-center gap-1 border-t bg-muted/40 px-3 py-1.5 text-center text-[11px] text-muted-foreground">
          <ShieldCheck className="size-3" />Điểm do thuật toán tính · AI chỉ giải thích · đã ẩn danh
        </p>
      </div>
    )

  return (
    <div className={cn("grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]", className)}>
      <div className="flex min-h-0 flex-col overflow-hidden rounded-2xl border bg-background shadow-xs">
        <div className="flex items-center gap-3 border-b px-4 py-3 md:px-6">
          <BotAvatar />
          <div className="min-w-0 flex-1">
            <h1 className="font-semibold leading-tight">Trợ lý AI</h1>
            <p className="truncate text-xs text-muted-foreground">Hỏi về CV của bạn và các việc làm được gợi ý{cv ? ` · đang dùng ${cv.filename}` : ""}</p>
          </div>
          <Button variant="outline" size="sm" aria-label="Xóa hội thoại" title="Xóa hội thoại" disabled={!msgs.length || clear.isPending} onClick={() => clear.mutate()}><Trash2 /><span className="hidden sm:inline">Xóa hội thoại</span></Button>
        </div>
        {body}
      </div>
      <ContextPanel cv={cv} cvSelect={cvSelect} onAsk={submit} busy={send.isPending || active == null} />
    </div>
  )
}

// Cột phải trang /chat: dữ liệu trợ lý dựa vào (CV đã ẩn danh + kết quả thuật toán) và nguyên tắc
function ContextPanel({ cv, cvSelect, onAsk, busy }: { cv?: CV; cvSelect: ReactNode; onAsk: (q: string) => void; busy: boolean }) {
  const recs = useQuery({ queryKey: ["match", cv?.id, 10], queryFn: () => api.matchJobs(cv!.id, 10), enabled: !!cv })
  const p = cv?.parsed
  const top = cv?.category_suggestions?.[0]
  const TopIcon = categoryIcon(top?.category)
  return (
    <aside className="hidden min-h-0 content-start gap-4 overflow-y-auto lg:grid">
      <section className="grid gap-3 rounded-2xl border bg-background p-4">
        <h2 className="text-sm font-semibold">Trợ lý đang dựa trên</h2>
        {cvSelect}
        {cv ? (
          <div className="grid gap-3">
            <div className="flex items-start gap-3">
              <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary"><FileText className="size-5" /></span>
              <div className="grid min-w-0">
                <span className="truncate text-sm font-medium" title={cv.filename}>{cv.filename}</span>
                <span className="truncate text-xs text-muted-foreground">{p?.title ?? "Chưa rõ chức danh"}</span>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div className="rounded-lg bg-muted/50 p-2"><div className="text-muted-foreground">Kinh nghiệm</div>
                <div className="font-medium">{p?.total_experience_months ? months(p.total_experience_months) : "Chưa ghi nhận"}</div></div>
              <div className="rounded-lg bg-muted/50 p-2"><div className="flex items-center gap-1 text-muted-foreground"><GraduationCap className="size-3" />Học vấn</div>
                <div className="font-medium">{p?.education_level ? EDU_LABEL[p.education_level] ?? p.education_level : "—"}</div></div>
            </div>
            {!!p?.technical_skills.length && (
              <div className="flex flex-wrap gap-1">
                {p.technical_skills.slice(0, 10).map((s) => <Badge key={s} variant="secondary">{s}</Badge>)}
                {p.technical_skills.length > 10 && <Badge variant="outline">+{p.technical_skills.length - 10}</Badge>}
              </div>
            )}
          </div>
        ) : <p className="text-sm text-muted-foreground">Chưa có CV đã phân tích.</p>}
      </section>

      {top && (
        <section className="flex items-center gap-3 rounded-2xl border bg-background p-4">
          <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-violet-100 text-violet-700"><TopIcon className="size-5" /></span>
          <div className="grid min-w-0">
            <span className="text-xs text-muted-foreground">Nhóm ngành gợi ý (kNN)</span>
            <span className="truncate text-sm font-medium" title={categoryName(top.category)}>{categoryName(top.category)}</span>
          </div>
        </section>
      )}

      {!!recs.data?.length && (
        <section className="grid gap-2 rounded-2xl border bg-background p-4">
          <h2 className="text-sm font-semibold">Việc làm khớp nhất</h2>
          {recs.data.slice(0, 3).map((r, i) => (
            <div key={r.job.id} className="flex items-center gap-2.5 rounded-lg p-1.5 hover:bg-muted/60">
              <ScoreRing value={r.score} size={36} stroke={4} />
              <div className="grid min-w-0 flex-1">
                <Link to={`/jobs/${r.job.id}`} className="truncate text-sm font-medium hover:text-primary" title={r.job.title}>{r.job.title}</Link>
                <span className="text-xs text-muted-foreground">phù hợp {pct(r.score)}</span>
              </div>
              <Button variant="ghost" size="icon-sm" aria-label={`Hỏi vì sao việc ${i + 1} phù hợp`} title="Hỏi trợ lý về việc này" disabled={busy}
                onClick={() => onAsk(`Vì sao việc ${i + 1} phù hợp với tôi?`)}><MessageCircleQuestion /></Button>
            </div>
          ))}
        </section>
      )}

      <section className="grid gap-2.5 rounded-2xl border bg-muted/40 p-4 text-xs text-muted-foreground">
        {[
          [ShieldCheck, "Thông tin cá nhân trong CV và câu hỏi được ẩn danh trước khi xử lý."],
          [Calculator, "Điểm phù hợp do thuật toán so khớp tính — trợ lý không tự chấm hay sửa điểm."],
          [Bot, "Trợ lý chỉ giải thích; quyết định tuyển dụng thuộc về nhà tuyển dụng."],
        ].map(([Icon, t]) => {
          const I = Icon as LucideIcon
          return <p key={t as string} className="flex gap-2"><I className="mt-0.5 size-3.5 shrink-0 text-primary" />{t as string}</p>
        })}
      </section>
    </aside>
  )
}
