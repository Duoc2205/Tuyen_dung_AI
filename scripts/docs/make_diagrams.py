"""Sinh sơ đồ draw.io cho chương 3 (đề cương 5.2: thiết kế bằng draw.io) -> docs/diagrams/*.drawio

  .venv/Scripts/python.exe -X utf8 scripts/docs/make_diagrams.py
  cd frontend && node scripts/render-diagrams.mjs        # xuất PNG -> docs/diagrams/png/ (dùng bộ hiển thị của draw.io)

Nội dung bám đúng mã nguồn hiện tại (vai trò, API, bảng CSDL, trạng thái hồ sơ, luồng xử lý CV) — mã đổi thì sửa
ở đây rồi chạy lại. File .drawio mở/sửa được bằng draw.io (app.diagrams.net hoặc bản cài trên máy).
"""
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "docs" / "diagrams"

INDIGO, INK, SLATE = "#4F46E5", "#1E1B4B", "#475569"
FONT = "fontFamily=Helvetica;fontSize=12;"
ACTOR = f"shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;fillColor=#FFFFFF;strokeColor={INK};fontStyle=1;labelBackgroundColor=#FFFFFF;{FONT}"
UC = f"ellipse;whiteSpace=wrap;html=1;spacingLeft=14;spacingRight=14;fillColor=#EEF2FF;strokeColor={INDIGO};{FONT}"
UC_SUB = f"ellipse;whiteSpace=wrap;html=1;spacingLeft=14;spacingRight=14;fillColor=#FFF7ED;strokeColor=#EA580C;{FONT}"
BOUNDARY = f"rounded=1;arcSize=2;whiteSpace=wrap;html=1;fillColor=none;strokeColor={SLATE};verticalAlign=top;fontStyle=1;fontSize=14;spacingTop=6;"
ASSOC = f"endArrow=none;html=1;strokeColor={SLATE};"
DEP = f"endArrow=open;endSize=10;dashed=1;html=1;strokeColor={SLATE};fontSize=11;labelBackgroundColor=#FFFFFF;"
NOTE = "shape=note;whiteSpace=wrap;html=1;size=14;fillColor=#FEF9C3;strokeColor=#CA8A04;align=left;spacingLeft=8;spacingRight=8;fontSize=11;"
TXT = "text;html=1;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;fontSize=11;"
BOX = f"rounded=1;arcSize=8;whiteSpace=wrap;html=1;fillColor=#EEF2FF;strokeColor={INDIGO};{FONT}"


class Diagram:
    """Bộ dựng XML draw.io tối giản: đỉnh (vertex), cạnh nối 2 đỉnh, cạnh tự do (theo tọa độ)."""

    def __init__(self, name: str, w: int, h: int):
        self.name, self.w, self.h, self.cells, self.n = name, w, h, [], 0

    def _id(self) -> str:
        self.n += 1
        return f"c{self.n}"

    def v(self, label, x, y, w, h, style, parent="1") -> str:
        i = self._id()
        self.cells.append(f'<mxCell id="{i}" value="{escape(label)}" style="{style}" vertex="1" parent="{parent}">'
                          f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
        return i

    def e(self, s, t, label="", style=ASSOC, pts=()) -> str:
        i = self._id()
        arr = "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in pts)
        self.cells.append(f'<mxCell id="{i}" value="{escape(label)}" style="{style}" edge="1" parent="1" source="{s}" target="{t}">'
                          f'<mxGeometry relative="1" as="geometry">{f"<Array as=\"points\">{arr}</Array>" if pts else ""}</mxGeometry></mxCell>')
        return i

    def fe(self, p1, p2, label="", style=ASSOC, pts=()) -> str:
        i = self._id()
        arr = "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in pts)
        self.cells.append(f'<mxCell id="{i}" value="{escape(label)}" style="{style}" edge="1" parent="1">'
                          f'<mxGeometry relative="1" as="geometry"><mxPoint x="{p1[0]}" y="{p1[1]}" as="sourcePoint"/>'
                          f'<mxPoint x="{p2[0]}" y="{p2[1]}" as="targetPoint"/>{f"<Array as=\"points\">{arr}</Array>" if pts else ""}'
                          f'</mxGeometry></mxCell>')
        return i

    def save(self, fname: str):
        # tác nhân vẽ sau cùng để nhãn (nền trắng) không bị đường nối gạch qua
        body = "".join(sorted(self.cells, key=lambda c: 'style="shape=umlActor;' in c))
        xml = (f'<mxfile host="tdai"><diagram id="{fname}" name="{escape(self.name)}">'
               f'<mxGraphModel dx="{self.w}" dy="{self.h}" grid="1" gridSize="10" guides="1" page="1" pageWidth="{self.w}" '
               f'pageHeight="{self.h}" math="0" shadow="0"><root><mxCell id="0"/><mxCell id="1" parent="0"/>{body}'
               f'</root></mxGraphModel></diagram></mxfile>')
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"{fname}.drawio").write_text(xml, encoding="utf-8")
        print("->", OUT / f"{fname}.drawio")


# ---------------------------------------------------------------- ca sử dụng tổng quát
def usecase_overview():
    """Mỗi nhóm tác nhân một cột ca sử dụng (trái: khách, ứng viên; phải: NTD, quản trị) để đường nối không cắt hình."""
    d = Diagram("Biểu đồ ca sử dụng tổng quát", 1060, 1040)
    d.v("Hệ thống tuyển dụng thông minh ứng dụng AI", 170, 20, 680, 1000, BOUNDARY)
    uw, uh, row, gap = 250, 52, 64, 34
    to_left, to_right = ASSOC + "entryX=0;entryY=0.5;", ASSOC + "entryX=1;entryY=0.5;"  # nối vào đầu elip phía tác nhân
    sec = ACTOR.replace("fillColor=#FFFFFF", "fillColor=#F1F5F9")
    left = [("Khách", ["Tìm kiếm, xem việc làm<br>(cả việc từ trang ngoài)", "Xem thị trường việc làm", "Đăng ký tài khoản", "Đăng nhập"]),
            ("Ứng viên", ["Nhận gợi ý việc làm và nhóm ngành", "Thử thêm kỹ năng", "Lưu việc làm", "Ứng tuyển, theo dõi hồ sơ",
                          "Trả lời lời mời ứng tuyển / nhận việc", "Quản lý dữ liệu cá nhân", "Quản lý CV (tải lên, xem trích xuất)",
                          "Hỏi đáp trợ lý AI"])]
    right = [("Nhà tuyển dụng", ["Quản lý tin tuyển dụng", "Kiểm tra tin trước khi đăng", "Xem ứng viên đã xếp hạng kèm giải thích",
                                 "Tìm ứng viên tiềm năng, mời ứng tuyển", "Quản lý quy trình tuyển dụng<br>(trạng thái, phỏng vấn)",
                                 "Xem tổng quan tuyển dụng"]),
             ("Quản trị viên", ["Quản lý người dùng, hỗ trợ tài khoản", "Quản lý tin tuyển dụng (ẩn tin vi phạm)", "Quản lý nhóm ngành",
                                "Quản lý nguồn việc làm ngoài", "Xem thống kê hệ thống"])]
    uc = {}
    for groups, ucx, ax in ((left, 200, 60), (right, 570, 930)):
        y = 70
        for actor, items in groups:
            a = d.v(actor, ax, y + len(items) * row / 2 - 45, 40, 80, ACTOR)
            for k, label in enumerate(items):
                uc[label.replace("<br>", " ")] = d.v(label, ucx, y + k * row, uw, uh, UC)
                d.e(a, uc[label.replace("<br>", " ")], "", to_left if groups is left else to_right)
            y += len(items) * row + gap
        if groups is right:
            auto = d.v("Tự động hóa quy trình<br>(sàng lọc sơ bộ, nhắc lịch, đóng tin<br>quá hạn, lấy việc từ trang ngoài)", ucx - 10, y, uw + 20, 70, UC)
            d.e(d.v("Bộ hẹn giờ<br>(5 phút/lần)", ax, y - 5, 40, 80, sec), auto, "", to_right)
    claude = d.v("Claude API<br>(LLM)", 60, 850, 40, 80, sec)
    d.e(claude, uc["Quản lý CV (tải lên, xem trích xuất)"], "", to_left)
    d.e(claude, uc["Hỏi đáp trợ lý AI"], "", to_left)
    d.v("Ứng viên, nhà tuyển dụng, quản trị viên phải <b>đăng nhập</b> đúng vai trò; mỗi vai trò chỉ thấy dữ liệu của mình. "
        "Claude API chỉ nhận văn bản <b>đã ẩn danh</b>.", 570, 940, 250, 76, NOTE)
    d.save("01_usecase_tong_quat")


# ---------------------------------------------------------------- ca sử dụng phân rã theo vai trò
def usecase_detail(fname, title, actor, items, extra_actor=None, note=None):
    """items: [(ca sử dụng, [(«include»|«extend», ca con[, nối tác nhân ngoài])], liên kết)]
    liên kết: None | "both" (tác nhân chính + tác nhân ngoài) | "ext" (chỉ tác nhân ngoài). Ca sử dụng nối với tác nhân
    ngoài phải đứng cuối: đường nối đi vòng phía dưới để không cắt hình nào."""
    row, top = 74, 70
    n_rows = sum(max(1, len(ch)) for _, ch, _ in items)
    bottom = top + n_rows * row
    h = bottom + (100 if note else 50)
    d = Diagram(title, 1100, h + 20)
    d.v(title, 170, 20, 760, h - 20, BOUNDARY)
    a = d.v(actor, 60, top + n_rows * row / 2 - 50, 40, 80, ACTOR)
    ext = d.v(extra_actor, 1000, top + n_rows * row / 2 - 50, 40, 80, ACTOR.replace("fillColor=#FFFFFF", "fillColor=#F1F5F9")) if extra_actor else None
    to_right = ASSOC + "entryX=1;entryY=0.5;"
    y = top
    for label, children, link in items:
        k = max(1, len(children))
        base = d.v(label, 220, y + (k * row - 60) / 2, 250, 60, UC)
        if link != "ext":
            d.e(a, base, "", ASSOC + "entryX=0;entryY=0.5;")
        if link and ext:  # đi xuống dưới cùng rồi sang trái, vào đáy elip
            cy = top + n_rows * row / 2 - 10
            d.e(ext, base, "", ASSOC + "exitX=1;exitY=0.5;entryX=0.5;entryY=1;",
                pts=((1065, cy), (1065, bottom + 14), (345, bottom + 14)))
        for j, (kind, sub, *flag) in enumerate(children):
            s = d.v(sub, 610, y + j * row + 4, 250, 54, UC_SUB)
            d.e(base, s, "«include»", DEP) if kind == "include" else d.e(s, base, "«extend»", DEP)
            if flag and ext:
                d.e(ext, s, "", to_right)
        y += k * row
    if note:
        d.v(note, 560, bottom + 34, 340, 34, NOTE)
    d.save(fname)


def usecase_roles():
    inc, ext = "include", "extend"
    usecase_detail("02_usecase_ung_vien", "Phân rã ca sử dụng — Ứng viên", "Ứng viên", [
        ("Tải CV lên<br>(PDF, Word, ảnh scan)", [(inc, "Ẩn danh thông tin cá nhân"), (inc, "Trích xuất thông tin<br>kèm câu trích dẫn", True)], None),
        ("Xem gợi ý việc làm", [(inc, "Xem giải thích điểm<br>(kỹ năng khớp / thiếu)"), (ext, "Thử thêm kỹ năng"),
                                (ext, "Tìm thêm việc cho CV<br>trên trang khác")], None),
        ("Xem gợi ý nhóm ngành", [], None),
        ("Tìm kiếm, lưu việc làm", [(ext, "Lọc theo lĩnh vực con,<br>hình thức làm việc"),
                                    (ext, "Ứng tuyển trên trang gốc<br>(việc từ trang ngoài)")], None),
        ("Ứng tuyển", [(ext, "Rút hồ sơ")], None),
        ("Nhận lời mời ứng tuyển<br>của nhà tuyển dụng", [(ext, "Ứng tuyển từ lời mời"), (ext, "Báo không quan tâm")], None),
        ("Theo dõi hồ sơ,<br>lịch phỏng vấn", [(ext, "Nhận lời / từ chối<br>lời mời nhận việc")], None),
        ("Quản lý tài khoản, dữ liệu", [(ext, "Cho phép NTD tìm thấy<br>hồ sơ ẩn danh"), (ext, "Tải về dữ liệu của tôi"),
                                        (ext, "Xóa tài khoản")], None),
        ("Nhận thông báo thời gian thực", [], None),
        ("Hỏi đáp trợ lý AI", [(inc, "Ẩn danh câu hỏi")], "both"),
    ], extra_actor="Claude API", note="Tiền điều kiện: đã đăng nhập với vai trò ứng viên")
    usecase_detail("03_usecase_nha_tuyen_dung", "Phân rã ca sử dụng — Nhà tuyển dụng", "Nhà tuyển dụng", [
        ("Đăng, sửa, đóng tin", [(ext, "Kiểm tra tin trước khi đăng"), (ext, "Đặt hạn nộp, ngưỡng<br>sàng lọc sơ bộ"),
                                 (ext, "Mở lại tin đã đóng<br>(chọn hạn mới)")], None),
        ("Xem ứng viên đã xếp hạng", [(inc, "Xem giải thích điểm"), (ext, "So sánh 2–3 ứng viên"), (ext, "Xuất danh sách CSV")], None),
        ("Tìm ứng viên tiềm năng<br>(ẩn danh, đã cho phép)", [(inc, "Xem giải thích điểm"), (ext, "Mời ứng tuyển")], None),
        ("Xem hồ sơ chi tiết<br>(ẩn danh)", [(ext, "Ghi chú hồ sơ")], None),
        ("Cập nhật trạng thái hồ sơ", [(ext, "Chuyển trạng thái hàng loạt"), (ext, "Hẹn lịch phỏng vấn")], None),
        ("Tiến hành phỏng vấn", [(ext, "Chấm phiếu đánh giá"), (ext, "Kết luận vòng<br>Đạt / Không đạt")], None),
        ("Xem tổng quan tuyển dụng", [(ext, "Xem báo cáo tuyển dụng")], None),
        ("Quản lý thông tin công ty", [], None),
        ("Tự động sàng lọc sơ bộ,<br>nhắc lịch, đóng tin quá hạn", [], "ext"),
    ], extra_actor="Bộ hẹn giờ", note="Tiền điều kiện: đã đăng nhập với vai trò nhà tuyển dụng")
    usecase_detail("04_usecase_quan_tri", "Phân rã ca sử dụng — Quản trị viên", "Quản trị viên", [
        ("Quản lý người dùng", [(ext, "Tìm, lọc người dùng"), (ext, "Khóa / mở tài khoản")], None),
        ("Hỗ trợ tài khoản", [(ext, "Cấp mật khẩu tạm<br>(quên mật khẩu)"), (ext, "Xóa tài khoản<br>theo yêu cầu")], None),
        ("Quản lý tin tuyển dụng", [(ext, "Ẩn / hiện tin vi phạm")], None),
        ("Quản lý nhóm ngành", [(ext, "Thêm, sửa nhóm ngành")], None),
        ("Xem thống kê hệ thống", [], None),
        ("Quản lý nguồn việc làm ngoài", [(ext, "Xem lịch sử đồng bộ"), (ext, "Đồng bộ ngay")], "both"),
    ], extra_actor="API việc làm<br>công khai", note="Tiền điều kiện: đã đăng nhập với vai trò quản trị")


# ---------------------------------------------------------------- biểu đồ tuần tự
LIFE = (f"shape=umlLifeline;perimeter=lifelinePerimeter;whiteSpace=wrap;html=1;container=0;collapsible=0;recursiveResize=0;"
        f"outlineConnect=0;size=44;fillColor=#EEF2FF;strokeColor={INDIGO};fontStyle=1;{FONT}")
MSG = f"html=1;verticalAlign=bottom;endArrow=block;endFill=1;strokeColor={INK};fontSize=11;labelBackgroundColor=#FFFFFF;"
RET = f"html=1;verticalAlign=bottom;endArrow=open;dashed=1;strokeColor={SLATE};fontSize=11;labelBackgroundColor=#FFFFFF;"
SELF = f"html=1;align=left;spacingLeft=4;endArrow=block;endFill=1;rounded=0;strokeColor={INK};fontSize=11;"
FRAME = "shape=umlFrame;whiteSpace=wrap;html=1;width=50;height=22;fillColor=none;strokeColor=#7C3AED;fontStyle=1;fontSize=11;"
GUARD = "text;html=1;align=left;verticalAlign=middle;fontSize=11;fontStyle=2;fontColor=#6D28D9;"


def sequence(fname, title, parts, steps, gap=165):
    """parts: [(khóa, nhãn, là_tác_nhân)]; steps: ("msg"|"ret", a, b, nhãn) | ("self", a, nhãn) |
    ("alt" | "loop", [(điều kiện, [steps])...]) — khung bao các bước con; alt chỉ có một nhánh thì ghi "opt" theo UML."""
    xs = {k: 60 + i * gap for i, (k, _, _) in enumerate(parts)}
    cx = {k: x + 55 for k, x in xs.items()}
    d = Diagram(title, 60 + len(parts) * gap, 200)
    later, num = [], [0]

    def run(items, y):
        for st in items:
            if st[0] in ("msg", "ret"):
                _, a, b, label = st
                num[0] += st[0] == "msg"
                later.append(("e", (cx[a], y), (cx[b], y), f"{num[0]}. {label}" if st[0] == "msg" else label,
                              MSG if st[0] == "msg" else RET, ()))
                y += 36
            elif st[0] == "self":
                _, a, label = st
                num[0] += 1
                later.append(("e", (cx[a], y), (cx[a] + 2, y + 22), f"{num[0]}. {label}", SELF,
                              ((cx[a] + 40, y), (cx[a] + 40, y + 22))))
                y += 50
            elif st[0] in ("alt", "loop"):
                y0, keys, seps = y, set(), []
                kind = "opt" if st[0] == "alt" and len(st[1]) == 1 else st[0]
                for k, (cond, sub) in enumerate(st[1]):
                    if k == 0:
                        later.append(("g", y0 + 11, cond))
                        y = y0 + 44
                    else:
                        seps.append(y - 6)
                        later.append(("g", y + 6, cond))
                        y += 30
                    keys |= _keys(sub)
                    y = run(sub, y)
                lo, hi = min(xs[k] for k in keys) - 12, max(xs[k] for k in keys) + 122
                later.append(("f", lo, y0, hi - lo, y - 14 - y0, seps, kind))
                y += 14
        return y

    end = run(steps, 112)
    for k, label, actor in parts:
        if actor:
            d.v(label, cx[k] - 14, 8, 28, 48, ACTOR)
            d.fe((cx[k], 74), (cx[k], end + 10), "", f"endArrow=none;dashed=1;html=1;strokeColor={INDIGO};")
        else:
            d.v(label, xs[k], 20, 110, end - 10, LIFE)
    for it in later:
        if it[0] == "e":
            d.fe(it[1], it[2], it[3], it[4], it[5])
        elif it[0] == "f":
            _, x, y, w, h, seps, kind = it
            d.v(kind, x, y, w, h, FRAME)
            for sy in seps:
                d.fe((x, sy), (x + w, sy), "", "endArrow=none;dashed=1;html=1;strokeColor=#7C3AED;")
            for g in [c for c in later if c[0] == "g" and y <= c[1] <= y + h]:
                d.v(g[2], x + 56, g[1] - 9, 360, 18, GUARD)
    d.h = end + 40
    d.save(fname)


def _keys(steps):
    out = set()
    for st in steps:
        if st[0] in ("msg", "ret"):
            out |= {st[1], st[2]}
        elif st[0] == "self":
            out.add(st[1])
        elif st[0] in ("alt", "loop"):
            for _, sub in st[1]:
                out |= _keys(sub)
    return out


def sequences():
    sequence("05_tuan_tu_phan_tich_cv", "Biểu đồ tuần tự — Tải và phân tích CV", [
        ("uv", "Ứng viên", True), ("fe", "Giao diện<br>(React)", False), ("api", "API<br>(FastAPI)", False),
        ("bg", "Tác vụ nền<br>(cv_pipeline)", False), ("ai", "Thư viện AI<br>(tdai)", False),
        ("llm", "Claude API", False), ("db", "PostgreSQL<br>+ pgvector", False)], [
        ("msg", "uv", "fe", "chọn file CV"),
        ("msg", "fe", "api", "POST /api/cvs (multipart)"),
        ("self", "api", "kiểm tra đuôi, chữ ký file, ≤ 10 MB"),
        ("msg", "api", "db", "lưu CV (pending)"),
        ("ret", "api", "fe", "201 Created"),
        ("msg", "api", "bg", "xử lý nền"),
        ("msg", "bg", "ai", "đọc file (pdfplumber / python-docx / OCR)"),
        ("msg", "bg", "ai", "ẩn danh (tên, email, SĐT, ngày sinh...)"),
        ("alt", [("[có khóa Claude API]", [
            ("msg", "bg", "llm", "văn bản ĐÃ ẨN DANH + lược đồ JSON"),
            ("ret", "llm", "bg", "JSON {value, evidence}"),
            ("msg", "bg", "ai", "kiểm tra trích dẫn, loại trường không có bằng chứng")]),
            ("[không có khóa / LLM lỗi]", [("msg", "bg", "ai", "trích xuất theo quy tắc")])]),
        ("msg", "bg", "ai", "embedding CV (multilingual-e5-small)"),
        ("msg", "bg", "db", "kNN 50 tin gần nhất -> top-3 nhóm ngành"),
        ("msg", "bg", "db", "lưu parsed, embedding, nhóm ngành (done)"),
        ("msg", "bg", "fe", "Socket.IO \"cv_parsed\""),
        ("ret", "fe", "uv", "hiện kết quả trích xuất + gợi ý"),
    ])
    sequence("06_tuan_tu_ung_tuyen_xep_hang", "Biểu đồ tuần tự — Ứng tuyển, xếp hạng và mời phỏng vấn", [
        ("uv", "Ứng viên", True), ("api", "API<br>(FastAPI)", False), ("sc", "Chấm điểm<br>(tdai.scoring)", False),
        ("auto", "Tự động hóa<br>(automation)", False), ("db", "PostgreSQL", False), ("rt", "Socket.IO", False),
        ("ntd", "Nhà tuyển dụng", True)], [
        ("msg", "uv", "api", "POST /api/applications {job_id, cv_id}"),
        ("self", "api", "kiểm tra tin còn mở, chưa quá hạn, chưa nộp"),
        ("msg", "api", "sc", "score_cv_job(CV, tin)"),
        ("ret", "sc", "api", "điểm + thành phần + kỹ năng khớp/thiếu"),
        ("msg", "api", "db", "lưu hồ sơ (submitted, score, giải thích)"),
        ("msg", "api", "auto", "auto_review(tin)"),
        ("alt", [("[tin có ngưỡng và điểm ≥ ngưỡng]", [("msg", "auto", "db", "chuyển \"Đang xem xét\" (không tự từ chối)")])]),
        ("ret", "api", "uv", "201 Created"),
        ("msg", "api", "rt", "báo \"new_application\""),
        ("msg", "rt", "ntd", "thông báo hồ sơ mới"),
        ("msg", "ntd", "api", "GET /api/applications/job/{id}"),
        ("msg", "api", "db", "hồ sơ của tin, sắp theo điểm"),
        ("ret", "api", "ntd", "danh sách xếp hạng, ẩn danh, kèm giải thích"),
        ("msg", "ntd", "api", "POST /api/applications/{id}/interviews {giờ, hình thức, địa điểm}"),
        ("self", "api", "kiểm tra bước hợp lệ, giờ tương lai, trùng lịch công ty"),
        ("msg", "api", "db", "lưu vòng phỏng vấn, trạng thái \"Phỏng vấn\", nhật ký"),
        ("msg", "api", "rt", "báo \"interview_scheduled\""),
        ("ret", "rt", "uv", "thông báo lịch hẹn (+ tệp .ics)"),
        ("ret", "api", "ntd", "hiện họ tên, email, SĐT"),
        ("msg", "uv", "api", "POST /api/interviews/{id}/respond (xác nhận / xin đổi lịch)"),
        ("msg", "api", "rt", "báo \"interview_response\" cho NTD"),
    ])
    sequence("07_tuan_tu_chatbot", "Biểu đồ tuần tự — Hỏi đáp trợ lý AI", [
        ("uv", "Ứng viên", True), ("fe", "Giao diện<br>(trợ lý AI)", False), ("api", "API chat", False),
        ("an", "Ẩn danh<br>(tdai.anonymize)", False), ("db", "PostgreSQL", False), ("llm", "Claude API", False),
        ("rule", "Chế độ cơ bản<br>(chat_rules)", False)], [
        ("msg", "uv", "fe", "nhập câu hỏi"),
        ("msg", "fe", "api", "POST /api/chat/{cv_id}"),
        ("msg", "api", "an", "ẩn danh câu hỏi"),
        ("msg", "api", "db", "CV đã ẩn danh, nhóm ngành, 5 việc gợi ý + điểm, 10 lượt gần nhất"),
        ("alt", [("[có khóa Claude API]", [
            ("msg", "api", "llm", "ngữ cảnh + câu hỏi (cấm tự chấm / sửa điểm)"),
            ("ret", "llm", "api", "câu trả lời diễn giải")]),
            ("[không có khóa / LLM lỗi]", [
                ("msg", "api", "rule", "nhận dạng ý định bằng từ khóa"),
                ("ret", "rule", "api", "trả lời theo mẫu từ cùng dữ liệu")])]),
        ("msg", "api", "db", "lưu câu hỏi + trả lời (nguồn llm | rule)"),
        ("ret", "api", "fe", "câu trả lời"),
        ("ret", "fe", "uv", "hiện câu trả lời"),
    ])
    sequence("11_tuan_tu_dong_bo_viec_ngoai", "Biểu đồ tuần tự — Đồng bộ việc làm từ trang ngoài theo lịch", [
        ("t", "Bộ hẹn giờ", True), ("auto", "Tự động hóa<br>(automation)", False),
        ("src", "Đồng bộ<br>(services.sources)", False), ("ext", "API việc làm<br>công khai", False),
        ("ai", "Thư viện AI<br>(tdai)", False), ("db", "PostgreSQL<br>+ pgvector", False), ("rt", "Socket.IO", False),
        ("uv", "Ứng viên", True)], [
        ("msg", "t", "auto", "mỗi 5 phút: tới khung 7h / 19h?"),
        ("msg", "auto", "src", "sync() (không chạy chồng)"),
        ("msg", "src", "db", "từ khóa tổng hợp: kỹ năng, nhóm ngành có ở ≥ 2 ứng viên"),
        ("loop", [("[mỗi nguồn đã qua khoảng cách tối thiểu: Remotive 6 giờ, Himalayas 2 giờ]", [
            ("msg", "src", "ext", "lượt chung + từng từ khóa"),
            ("ret", "ext", "src", "tin (JSON)"),
            ("self", "src", "chuẩn hóa; bỏ tin khác Anh–Việt, tin rác, tình nguyện"),
            ("msg", "src", "db", "thêm / cập nhật theo source_id; đóng tin không còn thấy; ghi source_syncs")])]),
        ("msg", "src", "ai", "mã hóa tin mới (multilingual-e5-small)"),
        ("msg", "src", "db", "nhóm ngành (danh mục gốc ánh xạ được, không thì kNN) + lĩnh vực con"),
        ("msg", "src", "db", "CV gần tin: bật báo việc, nhóm ngành của tin trong top-3"),
        ("self", "src", "score_cv_job ≥ ngưỡng -> một thông báo gộp / ứng viên"),
        ("msg", "src", "rt", "\"job_match\" (tin ngoài)"),
        ("ret", "rt", "uv", "thông báo việc mới; ứng tuyển trên trang gốc"),
    ])
    sequence("12_tuan_tu_tim_them_theo_cv", "Biểu đồ tuần tự — Ứng viên tự tìm thêm việc cho một CV trên trang khác", [
        ("uv", "Ứng viên", True), ("fe", "Giao diện<br>(React)", False), ("api", "API<br>(match/external)", False),
        ("src", "services.sources", False), ("ext", "Freelancer.com,<br>Jobicy, Himalayas", False),
        ("ai", "Thư viện AI<br>(tdai)", False), ("db", "PostgreSQL<br>+ pgvector", False)], [
        ("msg", "uv", "fe", "bấm \"Tìm thêm trên trang khác\""),
        ("msg", "fe", "api", "GET /api/match/external/{cv_id}"),
        ("msg", "api", "src", "cv_queries (≤ 3 từ khóa)"),
        ("ret", "api", "fe", "từ khóa sẽ gửi, số lượt còn"),
        ("msg", "uv", "fe", "xem đúng từ khóa, bấm \"Tìm ngay\""),
        ("msg", "fe", "api", "POST /api/match/external/{cv_id}"),
        ("alt", [("[đã dùng hết 3 lượt hôm nay]", [("ret", "api", "fe", "429 — thử lại vào ngày mai")]),
                 ("[còn lượt]", [
            ("msg", "api", "src", "search_for_cv(từ khóa)"),
            ("msg", "src", "ext", "từng từ khóa, 3 nguồn song song"),
            ("ret", "ext", "src", "tin (JSON)"),
            ("msg", "src", "db", "thêm / cập nhật tin; source_syncs (trigger cv, không lưu từ khóa)"),
            ("msg", "src", "ai", "mã hóa + nhóm ngành, lĩnh vực con cho tin mới"),
            ("msg", "api", "db", "tin tìm được đang mở"),
            ("self", "api", "giữ tin cùng nhóm ngành top-3 của CV"),
            ("msg", "api", "ai", "score_cv_job(CV, tin)"),
            ("ret", "api", "fe", "tin xếp theo điểm, có giải thích")])]),
        ("ret", "fe", "uv", "hiện kết quả; ứng tuyển trên trang gốc"),
    ])


# ---------------------------------------------------------------- trạng thái hồ sơ ứng tuyển
def states():
    """Đúng bảng FLOW trong backend/app/services/pipeline.py (chỉ các bước chuyển hợp lệ)."""
    d = Diagram("Biểu đồ trạng thái — Hồ sơ ứng tuyển", 1500, 650)
    st = f"rounded=1;arcSize=30;whiteSpace=wrap;html=1;fillColor=#EEF2FF;strokeColor={INDIGO};fontStyle=1;{FONT}"
    tr = f"html=1;endArrow=block;endFill=1;strokeColor={INK};fontSize=11;verticalAlign=bottom;labelBackgroundColor=#FFFFFF;"
    orth = tr + "edgeStyle=orthogonalEdgeStyle;rounded=1;"
    start = d.v("", 20, 205, 26, 26, "ellipse;html=1;fillColor=#1E1B4B;strokeColor=#1E1B4B;")
    xs = [120 + i * 270 for i in range(5)]
    ids = [d.v(n, x, 190, 130, 56, st) for n, x in zip(["Đã nộp", "Đang xem xét", "Phỏng vấn<br>(vòng 1, 2, …)", "Đã mời<br>nhận việc", "Đã tuyển"], xs)]
    end = d.v("", 1440, 204, 28, 28, "ellipse;shape=endState;html=1;fillColor=#1E1B4B;strokeColor=#1E1B4B;")
    d.e(start, ids[0], "nộp hồ sơ", tr)
    for i, lb in enumerate(["NTD xem xét, hoặc tự động<br>khi điểm ≥ ngưỡng của tin", "NTD hẹn phỏng vấn<br>(lộ họ tên, email, SĐT)",
                            "NTD gửi thư mời<br>(lương, ngày bắt đầu, hạn)", "ứng viên nhận lời<br>(hoặc NTD xác nhận)"]):
        d.e(ids[i], ids[i + 1], lb, tr)
    d.e(ids[4], end, "", tr)
    # bước tắt phía trên: nộp -> phỏng vấn, xem xét -> mời nhận việc (không qua phỏng vấn)
    d.e(ids[0], ids[2], "", orth + "exitX=0.7;exitY=0;entryX=0.3;entryY=0;", pts=((211, 140), (699, 140)))
    d.v("hẹn phỏng vấn ngay", 230, 118, 140, 20, TXT)
    d.e(ids[1], ids[3], "gửi thư mời không qua phỏng vấn", orth + "exitX=0.7;exitY=0;entryX=0.3;entryY=0;", pts=((481, 90), (969, 90)))
    d.e(ids[2], ids[2], "vòng tiếp / đổi lịch", orth + "exitX=0.75;exitY=0;entryX=0.95;entryY=0;", pts=((757, 165), (783, 165)))
    rej = d.v("Từ chối", xs[2], 430, 130, 56, st.replace("#EEF2FF", "#FEF2F2").replace(INDIGO, "#DC2626"))
    rl = tr.replace("verticalAlign=bottom;", "")
    for i, ex in enumerate([0.12, 0.35, 0.6, 0.88]):
        d.e(ids[i], rej, "", rl + f"exitX=0.5;exitY=1;entryX={ex};entryY=0;")
    d.v("NTD từ chối (kèm lý do nội bộ, thư cho ứng viên)<br>ở mọi bước trước khi tuyển; ở bước mời nhận việc:<br>"
        "ứng viên từ chối lời mời hoặc NTD rút lời mời", 805, 436, 330, 50, TXT + "align=left;")
    d.e(rej, ids[1], "mở lại hồ sơ", orth + "exitX=0;exitY=0.75;entryX=0.3;entryY=1;", pts=((429, 472),))
    d.e(rej, end, "", orth + "exitX=0.5;exitY=1;entryX=0.5;entryY=1;", pts=((725, 510), (1454, 510)))
    d.v("• Chỉ các bước chuyển trên hình là hợp lệ (API trả 409 nếu sai); NTD thao tác qua nút \"bước tiếp theo\", không chọn trạng thái tùy ý.<br>"
        "• Hệ thống <b>không bao giờ tự từ chối hay tự tuyển</b>: tự động chỉ chuyển sang \"Đang xem xét\", nhắc lịch, báo lời mời quá hạn.<br>"
        "• Trong \"Phỏng vấn\": NTD hẹn nhiều vòng, đổi / hủy lịch, chấm phiếu đánh giá; ứng viên xác nhận hoặc xin đổi lịch.<br>"
        "• Ứng viên rút hồ sơ được ở mọi trạng thái trừ \"Đã tuyển\". Mỗi bước ghi vào nhật ký hồ sơ (application_events) và báo qua Socket.IO.",
        20, 540, 900, 90, NOTE)
    d.save("08_trang_thai_ho_so")


# ---------------------------------------------------------------- ERD
def erd():
    """Bảng "applications" ở giữa: interviews + application_events phía trên, jobs bên trái, cvs bên phải, users bên dưới."""
    d = Diagram("Lược đồ cơ sở dữ liệu", 1560, 1060)
    head = ("swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=28;horizontalStack=0;resizeParent=1;"
            "resizeParentMax=0;resizeLast=0;collapsible=0;marginBottom=0;html=1;fillColor=#4F46E5;fontColor=#FFFFFF;"
            "strokeColor=#4F46E5;swimlaneFillColor=#FFFFFF;fontSize=12;")
    row = "text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;"
    tables = {
        "interviews": (650, 40, 250, ["<b>PK</b> id", "<i>FK</i> application_id", "round", "at, duration_min", "mode, location",
                                      "interviewer, message", "status", "candidate_response, response_note", "scorecard (json)",
                                      "notes, result, reminded_at", "created_at"]),
        "application_events": (970, 40, 250, ["<b>PK</b> id", "<i>FK</i> application_id", "actor", "type", "data (json)",
                                              "public", "created_at"]),
        "categories": (40, 340, 230, ["<b>PK</b> slug", "name"]),
        "companies": (40, 720, 230, ["<b>PK</b> id", "name", "description", "created_at"]),
        "jobs": (330, 340, 250, ["<b>PK</b> id", "<i>FK</i> company_id", "<i>FK</i> created_by", "title", "<i>FK</i> category",
                                 "description, requirements", "skills (json)", "edu_min, exp_months", "location",
                                 "salary_min, salary_max", "is_open", "deadline", "auto_review_min", "work_type, subcategory",
                                 "source, source_id", "external_url, org_name", "pay_text, seen_at",
                                 "embedding vector(384)", "created_at"]),
        "source_syncs": (40, 860, 230, ["<b>PK</b> id", "source, trigger", "started_at, finished_at", "queries (json)",
                                         "fetched, created", "updated, closed", "error"]),
        "saved_jobs": (330, 860, 230, ["<b>PK</b> id", "<i>FK</i> user_id", "<i>FK</i> job_id", "created_at"]),
        "applications": (650, 340, 250, ["<b>PK</b> id", "<i>FK</i> job_id", "<i>FK</i> cv_id", "<i>FK</i> candidate_id", "status",
                                         "score", "score_breakdown (json)", "note", "interview_at, interview_location",
                                         "interview_reminded_at", "offer_salary, offer_start", "offer_deadline, offer_message",
                                         "offered_at, offer_expired_at", "offer_response", "reject_reason", "created_at",
                                         "unique(job_id, candidate_id)"]),
        "users": (650, 760, 250, ["<b>PK</b> id", "email (unique)", "password_hash", "full_name", "role", "is_active",
                                  "<i>FK</i> company_id", "phone", "job_alerts, discoverable", "consent_at",
                                  "password_changed_at", "created_at"]),
        "cvs": (970, 340, 250, ["<b>PK</b> id", "<i>FK</i> owner_id", "filename, file_path", "text_anonymized", "parsed (json)",
                                "parse_method, parse_status", "category_suggestions (json)", "embedding vector(384)", "created_at"]),
        "chat_messages": (970, 600, 230, ["<b>PK</b> id", "<i>FK</i> user_id", "<i>FK</i> cv_id", "role", "source", "content", "created_at"]),
        "notifications": (970, 820, 230, ["<b>PK</b> id", "<i>FK</i> user_id", "type", "data (json)", "read", "created_at"]),
        "invitations": (1270, 340, 250, ["<b>PK</b> id", "<i>FK</i> job_id", "<i>FK</i> candidate_id", "<i>FK</i> cv_id",
                                         "<i>FK</i> invited_by", "score", "message", "status", "created_at, responded_at",
                                         "unique(job_id, candidate_id)"]),
    }
    ids, geo = {}, {}
    for name, (x, y, w, cols) in tables.items():
        h = 28 + 20 * len(cols)
        t = d.v(name, x, y, w, h, head)
        for i, c in enumerate(cols):
            d.v(c, 0, 28 + 20 * i, w, 20, row, parent=t)
        ids[name], geo[name] = t, (x, y, w, h)

    def ry(name, y):  # tọa độ y tuyệt đối -> tỷ lệ theo chiều cao bảng (để đường nối thẳng hàng)
        return round((y - geo[name][1]) / geo[name][3], 3)

    rel = ("edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=ERmany;startArrow=ERmandOne;endFill=0;startFill=0;"
           "strokeColor=#475569;")
    for a, b, ex, ey, nx, ny, pts in [
        ("categories", "jobs", 1, 0.5, 0, ry("jobs", 374), ()),
        ("companies", "jobs", 1, 0.3, 0, ry("jobs", 653), ((300, 752), (300, 653))),
        ("companies", "users", 1, 0.7, 0, ry("users", 796), ()),
        ("jobs", "saved_jobs", 0.4, 1, 0.43, 0, ()),
        ("users", "saved_jobs", 0, ry("users", 920), 1, ry("saved_jobs", 920), ()),
        ("jobs", "applications", 1, ry("jobs", 410), 0, ry("applications", 410), ()),
        ("users", "applications", 0.5, 0, 0.5, 1, ()),
        ("cvs", "applications", 0, ry("cvs", 402), 1, ry("applications", 402), ()),
        ("users", "cvs", 0.9, 0, 0, ry("cvs", 500), ((875, 735), (935, 735), (935, 500))),
        ("users", "chat_messages", 1, ry("users", 790), 0, ry("chat_messages", 740), ()),
        ("users", "notifications", 1, ry("users", 900), 0, ry("notifications", 900), ()),
        ("cvs", "chat_messages", 0.5, 1, 0.54, 0, ()),
        ("applications", "interviews", 0.5, 0, 0.5, 1, ()),
        ("applications", "application_events", 1, ry("applications", 360), 0, ry("application_events", 124), ((935, 360), (935, 124))),
        ("cvs", "invitations", 1, ry("cvs", 400), 0, ry("invitations", 400), ()),
        ("jobs", "invitations", 0.6, 0, 0.5, 0, ((480, 318), (1395, 318))),
        ("users", "invitations", 1, ry("users", 1000), 0.5, 1, ((1395, 1000),)),
    ]:
        d.e(ids[a], ids[b], "", rel + f"exitX={ex};exitY={ey};entryX={nx};entryY={ny};", pts=pts)
    d.save("09_erd")


# ---------------------------------------------------------------- kiến trúc triển khai
def architecture():
    d = Diagram("Kiến trúc và triển khai", 1640, 560)
    grp = f"rounded=1;arcSize=3;whiteSpace=wrap;html=1;fillColor=none;dashed=1;strokeColor={SLATE};verticalAlign=top;align=left;spacingLeft=10;spacingTop=4;fontStyle=1;fontSize=12;"
    ext = BOX.replace("#EEF2FF", "#F1F5F9").replace(INDIGO, SLATE)
    db = f"shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;size=12;fillColor=#ECFDF5;strokeColor=#059669;{FONT}"
    arrow = f"html=1;endArrow=block;endFill=1;strokeColor={INK};fontSize=11;labelBackgroundColor=#FFFFFF;"
    br = d.v("<b>Trình duyệt</b><br>React + TypeScript<br>Tailwind + shadcn/ui<br>Recharts, Socket.IO client", 30, 90, 190, 100, ext)
    d.v("Máy chủ (VPS) — Docker Compose", 270, 20, 1110, 510, grp)
    caddy = d.v("<b>Caddy</b><br>HTTPS (Let's Encrypt)<br><i>chỉ bản VPS</i>", 300, 100, 150, 80, BOX)
    nginx = d.v("<b>frontend</b> (nginx)<br>phục vụ giao diện tĩnh,<br>chuyển tiếp /api, /socket.io<br>gzip, header bảo mật", 500, 90, 200, 100, BOX)
    be = d.v("<b>backend</b><br>FastAPI + python-socketio<br>JWT, phân quyền 3 vai trò<br>tác vụ nền phân tích CV<br>vòng tự động hóa (5 phút)", 840, 85, 250, 110, BOX)
    lib = d.v("<b>tdai</b> (thư viện AI)<br>đọc CV, ẩn danh, trích xuất,<br>embedding, BM25, kNN nhóm ngành,<br>chấm điểm, kiểm tra tin", 840, 270, 250, 100, BOX)
    model = d.v("Sentence Transformers<br>multilingual-e5-small", 840, 430, 250, 50, BOX.replace("#EEF2FF", "#F5F3FF"))
    pg = d.v("<b>db</b><br>PostgreSQL 17<br>+ pgvector, pg_trgm", 1180, 85, 180, 110, db)
    files = d.v("Thư mục tải lên<br>(file CV gốc, tên ngẫu nhiên)", 500, 290, 200, 60, ext)
    claude = d.v("<b>Claude API</b> (Anthropic)<br>trích xuất CV, trợ lý AI", 1440, 285, 180, 70, ext)
    jobs_api = d.v("<b>API việc làm công khai</b><br>Freelancer.com, Jobicy,<br>Remotive, Himalayas", 1440, 100, 180, 80, ext)
    d.e(br, caddy, "HTTPS", arrow)
    d.e(caddy, nginx, "HTTP", arrow)
    d.e(nginx, be, "/api, WebSocket", arrow)
    d.e(be, lib, "gọi", arrow)
    d.e(lib, model, "mã hóa", arrow)
    d.e(be, pg, "SQL, pgvector", arrow)
    d.e(be, files, "lưu / đọc", arrow + "edgeStyle=orthogonalEdgeStyle;rounded=1;exitX=0;exitY=0.85;entryX=1;entryY=0.5;",
        pts=((780, 178), (780, 320)))
    d.e(lib, claude, "chỉ văn bản ĐÃ ẨN DANH", arrow)
    d.e(be, jobs_api, "theo khung giờ: từ khóa tổng hợp, không gửi CV",
        arrow + "edgeStyle=orthogonalEdgeStyle;rounded=1;exitX=0.5;exitY=0;entryX=0.5;entryY=0;", pts=((965, 55), (1530, 55)))
    d.save("10_kien_truc")


if __name__ == "__main__":
    usecase_overview()
    usecase_roles()
    sequences()
    states()
    erd()
    architecture()
