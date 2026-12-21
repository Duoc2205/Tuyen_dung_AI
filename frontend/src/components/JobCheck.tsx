// Kết quả "Kiểm tra tin trước khi đăng": câu chữ có thể phân biệt đối xử, độ đầy đủ, so với tin tương tự.
// Tất cả là quy tắc + thống kê; NTD tự quyết định sửa hay không.
import { AlertTriangle, BadgeCheck, Briefcase, CircleAlert, Layers, Plus, Users, Wallet } from "lucide-react"

import type { JobCheck } from "@/lib/api"
import { categoryName, months } from "@/lib/labels"
import { cn } from "@/lib/utils"

const fmt = (x: number | null | undefined) => (x == null ? "—" : `${(Math.round(x * 10) / 10).toLocaleString("vi-VN")} tr`)

export function JobCheckPanel({ r, skills, category, onAddSkill, onCategory }: {
  r: JobCheck; skills: string[]; category: string | null
  onAddSkill: (s: string) => void; onCategory: (c: string) => void
}) {
  const high = r.bias.filter((b) => b.severity === "high").length
  return (
    <div className="grid gap-3 rounded-xl border bg-muted/30 p-4 text-sm" aria-live="polite">
      <div className={cn("flex items-center gap-2 font-semibold", r.ok ? "text-emerald-700" : "text-red-700")}>
        {r.ok ? <BadgeCheck className="size-5" /> : <AlertTriangle className="size-5" />}
        {r.ok ? (r.bias.length ? "Không có câu chữ cần sửa — vài chỗ nên xem lại" : "Không thấy câu chữ phân biệt đối xử")
          : `${high} chỗ cần sửa vì có thể phân biệt đối xử`}
      </div>

      {r.bias.map((b, i) => (
        <div key={i} className={cn("grid gap-1 rounded-lg border-l-4 bg-background p-3",
          b.severity === "high" ? "border-red-500" : "border-amber-400")}>
          <div className="flex flex-wrap items-center gap-2">
            <span className={cn("rounded px-1.5 py-0.5 text-xs font-medium",
              b.severity === "high" ? "bg-red-50 text-red-700" : "bg-amber-50 text-amber-800")}>
              {b.severity === "high" ? "Cần sửa" : "Nên xem lại"} · {b.label}
            </span>
          </div>
          <q className="italic text-foreground">{b.quote}</q>
          <p className="text-xs text-muted-foreground">{b.advice}</p>
        </div>
      ))}

      {r.completeness.length > 0 && (
        <div className="grid gap-1">
          <p className="font-medium">Tin còn thiếu</p>
          <ul className="grid gap-1">
            {r.completeness.map((t) => (
              <li key={t.field + t.text} className="flex gap-2 text-muted-foreground"><CircleAlert className="mt-0.5 size-4 shrink-0 text-amber-500" />{t.text}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-2">
        <Tile icon={Wallet} title={`Lương ở ${r.salary.n} tin tương tự có ghi lương`}>
          {r.salary.median == null ? "Chưa đủ dữ liệu" : <>
            Khoảng phổ biến <b>{fmt(r.salary.p25)} – {fmt(r.salary.p75)}</b>/tháng, trung vị <b>{fmt(r.salary.median)}</b>
            {r.salary.position && <span className={cn("ml-1", r.salary.position === "low" ? "text-amber-700" : "text-muted-foreground")}>
              · mức của bạn {r.salary.position === "low" ? "thấp hơn phổ biến" : r.salary.position === "high" ? "cao hơn phổ biến" : "trong khoảng phổ biến"}
            </span>}
          </>}
        </Tile>
        <Tile icon={Users} title="Ứng viên phù hợp trong hệ thống">
          <b>{r.matching_candidates}</b> ứng viên có CV đạt từ {Math.round(r.match_threshold * 100)}% (thuật toán so khớp; chỉ hiện con số)
        </Tile>
        <Tile icon={Briefcase} title="Kinh nghiệm ở tin tương tự">
          {r.experience_median == null ? "—" : r.experience_median === 0 ? <>Phần lớn <b>không yêu cầu</b> kinh nghiệm</>
            : <>Trung vị <b>{months(r.experience_median)}</b></>}
        </Tile>
        <Tile icon={Layers} title="Nhóm ngành của tin tương tự">
          <div className="flex flex-wrap gap-1.5">
            {r.category_votes.map((c) => (
              <button key={c.category} type="button" onClick={() => onCategory(c.category)}
                className={cn("rounded-full border px-2 py-0.5 text-xs hover:border-primary",
                  c.category === category && "border-primary bg-primary/10 text-primary")}>
                {categoryName(c.category)} {Math.round(c.share * 100)}%
              </button>
            ))}
          </div>
          {!r.category_ok && <p className="mt-1 text-xs text-amber-700">Nhóm ngành đang chọn khác với các tin tương tự — bấm để đổi.</p>}
        </Tile>
      </div>

      {r.suggested_skills.length > 0 && (
        <div className="grid gap-1.5">
          <p className="font-medium">Kỹ năng hay có ở {r.similar.n} tin tương tự mà tin này chưa ghi <span className="font-normal text-muted-foreground">(bấm để thêm)</span></p>
          <div className="flex flex-wrap gap-1.5">
            {r.suggested_skills.map((s) => {
              const added = skills.some((x) => x.toLowerCase() === s.skill)
              return (
                <button key={s.skill} type="button" disabled={added} onClick={() => onAddSkill(s.skill)}
                  className="flex items-center gap-1 rounded-full border bg-background px-2.5 py-0.5 text-xs hover:border-primary disabled:opacity-50">
                  <Plus className="size-3" />{s.skill}<span className="text-muted-foreground">{Math.round(s.share * 100)}%</span>
                </button>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}

function Tile({ icon: Icon, title, children }: { icon: typeof Wallet; title: string; children: React.ReactNode }) {
  return (
    <div className="grid content-start gap-1 rounded-lg border bg-background p-3">
      <p className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground"><Icon className="size-3.5" />{title}</p>
      <div>{children}</div>
    </div>
  )
}
