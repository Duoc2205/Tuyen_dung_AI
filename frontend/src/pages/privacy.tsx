// Chính sách dữ liệu: nói rõ thu thập gì, xử lý thế nào (ẩn danh trước khi gửi AI), quyền của người dùng (NĐ 13/2023/NĐ-CP)
import { ShieldCheck } from "lucide-react"
import type { ReactNode } from "react"

import { Card, CardContent } from "@/components/ui/card"

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="grid gap-2">
      <h2 className="text-lg font-semibold">{title}</h2>
      <div className="grid gap-2 text-sm leading-relaxed text-muted-foreground">{children}</div>
    </section>
  )
}

export function PrivacyPage() {
  return (
    <div className="mx-auto grid w-full max-w-3xl gap-6 px-4 py-10">
      <div className="flex items-center gap-3">
        <div className="grid size-11 place-items-center rounded-xl bg-primary/10 text-primary"><ShieldCheck className="size-6" /></div>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Chính sách dữ liệu</h1>
          <p className="text-sm text-muted-foreground">Áp dụng cho hệ thống Tuyển dụng AI, tham chiếu Nghị định 13/2023/NĐ-CP về bảo vệ dữ liệu cá nhân.</p>
        </div>
      </div>
      <Card>
        <CardContent className="grid gap-6">
          <Section title="1. Dữ liệu được thu thập">
            <ul className="list-disc space-y-1 pl-5">
              <li>Thông tin tài khoản: họ tên, email, số điện thoại liên hệ (nếu bạn tự thêm), mật khẩu (chỉ lưu dạng băm, không ai đọc được), vai trò; tên công ty với nhà tuyển dụng.</li>
              <li>CV ứng viên tải lên (PDF, Word, ảnh) và kết quả phân tích: kỹ năng, kinh nghiệm, học vấn, nhóm ngành phù hợp.</li>
              <li>Hồ sơ ứng tuyển, trạng thái, ghi chú của nhà tuyển dụng; hội thoại với trợ lý AI; thông báo.</li>
            </ul>
          </Section>
          <Section title="2. Mục đích xử lý">
            <p>Chỉ để gợi ý việc làm và nhóm ngành cho ứng viên, xếp hạng hồ sơ kèm giải thích cho nhà tuyển dụng, trả lời câu hỏi của ứng viên về CV và việc làm được gợi ý, báo cho ứng viên khi có tin mới phù hợp (tắt được trong Hồ sơ cá nhân; nhà tuyển dụng không biết ai được báo), và thống kê tổng hợp cho quản trị viên.</p>
          </Section>
          <Section title="3. Ẩn danh trước khi phân tích bằng AI">
            <p>Trước khi CV được phân tích, hệ thống tự động che: họ tên, email, số điện thoại, đường link, ngày/năm sinh, tuổi, mã số sinh viên, CCCD, số nhà, và các thông tin không liên quan năng lực như giới tính, tình trạng hôn nhân, dân tộc, tôn giáo, chiều cao, cân nặng. Chỉ văn bản đã che mới được gửi tới dịch vụ mô hình ngôn ngữ (Claude API của Anthropic) để trích xuất thông tin; câu hỏi gửi trợ lý AI cũng được che theo cùng cách.</p>
            <p>Mô hình ngôn ngữ chỉ đọc CV và diễn giải kết quả. Điểm phù hợp do thuật toán của hệ thống tính trên kỹ năng, kinh nghiệm, học vấn và độ tương đồng nội dung.</p>
          </Section>
          <Section title="4. Hệ thống không tự quyết định tuyển dụng">
            <p>Điểm và xếp hạng chỉ hỗ trợ sàng lọc; quyết định mời phỏng vấn, tuyển hay từ chối thuộc về nhà tuyển dụng. Khi sàng lọc, nhà tuyển dụng chỉ thấy “Ứng viên ẩn danh”; họ tên, email và số điện thoại (nếu có) của ứng viên chỉ hiện khi hồ sơ được mời phỏng vấn.</p>
          </Section>
          <Section title="5. Ai được xem dữ liệu">
            <ul className="list-disc space-y-1 pl-5">
              <li>Ứng viên: chỉ CV, hồ sơ và hội thoại của mình.</li>
              <li>Nhà tuyển dụng: chỉ hồ sơ nộp vào tin của công ty mình, theo quy tắc ẩn danh ở mục 4.</li>
              <li>Quản trị viên: danh sách tài khoản, tin tuyển dụng và số liệu thống kê tổng hợp.</li>
            </ul>
          </Section>
          <Section title="6. Quyền của bạn">
            <ul className="list-disc space-y-1 pl-5">
              <li>Xem và tải về toàn bộ dữ liệu của mình: Hồ sơ cá nhân → “Tải dữ liệu của tôi”.</li>
              <li>Xóa CV bất kỳ lúc nào (file gốc bị xóa khỏi máy chủ); rút hồ sơ ứng tuyển.</li>
              <li>Xóa tài khoản cùng toàn bộ dữ liệu (ứng viên tự thực hiện; nhà tuyển dụng liên hệ quản trị viên).</li>
              <li>Rút lại sự đồng ý bằng cách xóa tài khoản; sửa họ tên, đổi mật khẩu trong Hồ sơ cá nhân.</li>
            </ul>
          </Section>
          <Section title="7. Lưu trữ">
            <p>Dữ liệu được lưu đến khi bạn xóa. Đây là hệ thống phục vụ đồ án tốt nghiệp; dữ liệu không được bán hay chia sẻ cho bên thứ ba ngoài dịch vụ mô hình ngôn ngữ nêu ở mục 3 (chỉ nhận văn bản đã ẩn danh) và từ khóa tìm việc nêu ở mục 8.</p>
          </Section>
          <Section title="8. Việc làm từ trang việc làm khác">
            <p>Hệ thống lấy thêm tin qua API công khai của Freelancer.com, Jobicy, Remotive và Himalayas. Thứ duy nhất gửi tới các trang này là từ khóa tìm kiếm: theo lịch, chỉ kỹ năng, nhóm ngành có ở CV của từ 2 ứng viên trở lên (không gắn với ai); khi bạn bấm “Tìm thêm trên trang khác” cho một CV, tối đa 3 từ khóa — nhóm ngành phù hợp và tên kỹ năng trong CV đó — được hiện cho bạn xem trước khi gửi. Không gửi CV, họ tên hay thông tin liên hệ. Bạn ứng tuyển các tin này trên trang gốc.</p>
          </Section>
        </CardContent>
      </Card>
    </div>
  )
}
