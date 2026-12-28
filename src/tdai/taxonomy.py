"""Lĩnh vực con trong từng nhóm ngành và hình thức làm việc của tin tuyển dụng.

Lĩnh vực con: gán theo quy tắc từ khóa trên tiêu đề tin (rồi tới danh sách kỹ năng) — đọc được, giải thích được, không học
trên dữ liệu nên không có rò rỉ train/test. Từ khóa chọn từ các cụm tiêu đề hay gặp của 35.440 tin VietJobs trong từng
nhóm ngành, thêm từ tiếng Anh tương đương để dùng được cho tin từ nguồn ngoài (Freelancer.com, Jobicy, Remotive, Himalayas).
Thứ tự trong mỗi nhóm có nghĩa: mục cụ thể đứng trước, mục rộng đứng sau; tin không khớp mục nào -> "khac".
"""
import re
from functools import lru_cache

OTHER = "khac"
OTHER_NAME = "Khác"

# nhóm ngành -> [(mã lĩnh vực con, tên, từ khóa)]
SUBCATEGORIES: dict[str, list[tuple[str, str, list[str]]]] = {
    "công_nghệ_thông_tin_kỹ_thuật_số": [
        ("di_dong", "Ứng dụng di động", ["mobile", "android", "ios", "flutter", "react native", "swift", "kotlin", "ứng dụng di động"]),
        ("du_lieu_ai", "Dữ liệu và AI", ["data", "dữ liệu", "ai", "machine learning", "deep learning", "học máy", "trí tuệ nhân tạo",
                                         "bi", "power bi", "big data", "llm", "computer vision", "nlp", "chatbot", "artificial intelligence"]),
        ("kiem_thu", "Kiểm thử phần mềm", ["tester", "test", "testing", "kiểm thử", "qa", "qc", "quality assurance"]),
        ("he_thong_mang", "Hệ thống, mạng và bảo mật", ["devops", "hệ thống", "mạng", "network", "system", "sysadmin", "cloud", "aws",
                                                         "azure", "helpdesk", "it support", "bảo mật", "security", "an ninh mạng",
                                                         "cybersecurity", "server", "dba", "infrastructure", "sre"]),
        ("nghiep_vu_du_an", "Phân tích nghiệp vụ, quản lý dự án", ["ba", "business analyst", "phân tích nghiệp vụ", "project manager",
                                                                     "quản lý dự án", "pm", "product owner", "product manager",
                                                                     "scrum master", "brse", "cầu nối"]),
        ("ui_ux", "Thiết kế UI/UX", ["ui", "ux", "figma", "product designer"]),
        ("lap_trinh", "Lập trình phần mềm và web", ["lập trình", "developer", "dev", "phát triển phần mềm", "software", "engineer",
                                                     "kỹ sư phần mềm", "web", "website", "frontend", "front end", "front-end", "backend",
                                                     "back end", "back-end", "fullstack", "full stack", "full-stack", "php", "laravel",
                                                     "wordpress", "nodejs", "node.js", "react", "reactjs", "vue", "angular", ".net",
                                                     "java", "python", "golang", "c#", "c++", "ruby", "odoo", "erp", "shopify",
                                                     "javascript", "typescript", "programmer", "blockchain", "game", "unity"]),
        ("kinh_doanh_it", "Kinh doanh, tư vấn giải pháp CNTT", ["kinh doanh", "sales", "tư vấn", "giải pháp", "presales", "pre-sales"]),
    ],
    "kinh_doanh_bán_hàng_chăm_sóc_khách_hàng": [
        ("cskh", "Chăm sóc khách hàng", ["chăm sóc khách hàng", "cskh", "customer service", "customer support", "customer success",
                                          "call center", "tổng đài", "hỗ trợ khách hàng", "dịch vụ khách hàng"]),
        ("telesales", "Telesales", ["telesale", "telesales", "bán hàng qua điện thoại"]),
        ("tmdt", "Thương mại điện tử", ["thương mại điện tử", "sàn", "ecommerce", "e-commerce", "shopee", "tiktok shop", "lazada",
                                         "amazon", "livestream"]),
        ("cua_hang", "Bán hàng tại cửa hàng", ["cửa hàng", "showroom", "siêu thị", "thu ngân", "cashier", "retail", "bán lẻ"]),
        ("b2b", "Kinh doanh doanh nghiệp, dự án, kênh", ["b2b", "dự án", "doanh nghiệp", "key account", "đại lý", "kênh", "phân phối",
                                                          "account manager", "account executive", "business development",
                                                          "phát triển kinh doanh", "phát triển thị trường", "thị trường"]),
        ("tu_van_ban_hang", "Tư vấn bán hàng", ["tư vấn", "sales", "sale", "bán hàng", "kinh doanh", "consultant", "tuyển sinh"]),
        ("van_hanh_kd", "Vận hành, quản lý kinh doanh", ["vận hành", "operations", "quản lý", "giám sát", "điều hành", "trưởng nhóm"]),
    ],
    "marketing_truyền_thông_quảng_cáo_nội_dung": [
        ("video", "Video và livestream", ["video", "quay", "dựng", "editor", "livestream", "streamer", "youtube", "motion"]),
        ("noi_dung", "Nội dung và mạng xã hội", ["content", "nội dung", "copywriter", "copywriting", "social media", "mạng xã hội",
                                                  "fanpage", "tiktok", "biên tập", "writer", "writing", "viết bài", "blog", "kol", "koc",
                                                  "community", "article"]),
        ("digital", "Digital marketing, quảng cáo", ["digital", "ads", "quảng cáo", "facebook ads", "google ads", "performance", "seo",
                                                       "sem", "email marketing", "growth", "ppc", "media buyer"]),
        ("thiet_ke_tt", "Thiết kế truyền thông", ["thiết kế", "designer", "đồ họa", "graphic", "design"]),
        ("thuong_hieu", "Thương hiệu, PR, sự kiện", ["thương hiệu", "brand", "pr", "truyền thông", "sự kiện", "event",
                                                      "communications", "public relations"]),
        ("trade", "Trade marketing, nghiên cứu thị trường", ["trade marketing", "trade", "nghiên cứu thị trường", "market research"]),
        ("marketing_chung", "Marketing tổng hợp", ["marketing", "tiếp thị"]),
    ],
    "tài_chính_kế_toán_ngân_hàng_bảo_hiểm": [
        ("kiem_toan", "Kiểm toán, kiểm soát nội bộ", ["kiểm toán", "audit", "auditor", "kiểm soát nội bộ", "kiểm soát", "internal control"]),
        ("ngan_hang", "Ngân hàng, tín dụng", ["ngân hàng", "bank", "banking", "tín dụng", "credit", "giao dịch viên", "teller",
                                               "thẩm định", "quan hệ khách hàng", "thu hồi nợ", "khách hàng cá nhân", "khách hàng doanh nghiệp"]),
        ("bao_hiem", "Bảo hiểm", ["bảo hiểm", "insurance"]),
        ("ke_toan", "Kế toán, thuế", ["kế toán", "accountant", "accounting", "bookkeeper", "bookkeeping", "thuế", "tax", "công nợ",
                                       "payroll", "tính lương", "giá thành"]),
        ("tai_chinh", "Tài chính, đầu tư", ["đầu tư", "investment", "chứng khoán", "securities", "phân tích tài chính",
                                             "financial", "finance", "tài chính", "fp&a", "cfo", "treasury"]),
    ],
    "nhân_sự_hành_chính_pháp_chế_tư_vấn": [
        ("tuyen_dung", "Tuyển dụng", ["tuyển dụng", "recruiter", "recruitment", "recruiting", "talent acquisition", "headhunter"]),
        ("dao_tao_ns", "Đào tạo nội bộ", ["đào tạo", "training", "l&d"]),
        ("phap_che", "Pháp chế, luật", ["pháp chế", "pháp lý", "luật", "legal", "lawyer", "luật sư", "compliance", "tuân thủ"]),
        ("hanh_chinh", "Hành chính, văn phòng, trợ lý", ["hành chính", "văn phòng", "admin", "thư ký", "trợ lý", "secretary",
                                                         "assistant", "lễ tân", "receptionist", "nhập liệu", "data entry",
                                                         "virtual assistant"]),
        ("nhan_su", "Nhân sự tổng hợp, C&B", ["nhân sự", "hr", "c&b", "hrbp", "human resources", "people"]),
        ("tu_van", "Tư vấn doanh nghiệp", ["tư vấn", "consultant", "consulting", "strategy"]),
    ],
    "sản_xuất_lao_động_phổ_thông_cơ_khí": [
        ("qa_qc", "Quản lý chất lượng (QA/QC)", ["qa", "qc", "chất lượng", "quality", "kcs", "iso"]),
        ("co_khi", "Cơ khí, bảo trì", ["cơ khí", "mechanical", "bảo trì", "maintenance", "sửa chữa", "cnc", "hàn", "khuôn", "ô tô"]),
        ("ke_hoach_sx", "Kế hoạch, quản lý sản xuất", ["kế hoạch", "planning", "planner", "quản lý sản xuất", "giám sát sản xuất",
                                                        "quản đốc", "tổ trưởng", "production"]),
        ("kho_lai_xe", "Kho, lái xe, giao hàng", ["kho", "thủ kho", "lái xe", "tài xế", "driver", "giao hàng", "phụ xe", "bốc xếp"]),
        ("pho_thong", "Lao động phổ thông, công nhân", ["công nhân", "lao động phổ thông", "worker", "may", "đóng gói", "bảo vệ",
                                                         "tạp vụ", "vệ sinh"]),
        ("ky_thuat_sx", "Kỹ thuật sản xuất, R&D", ["kỹ sư", "kỹ thuật", "r&d", "r d", "nghiên cứu", "phát triển sản phẩm", "engineer",
                                                     "technician", "vận hành", "sourcing", "manufacturing"]),
        ("van_phong_sx", "Văn phòng nhà máy", ["kế toán", "hành chính", "nhân sự", "kinh doanh", "bán hàng", "sale", "sales", "trợ lý",
                                               "lễ tân", "đơn hàng", "mua hàng", "thiết kế", "an toàn", "phục vụ", "thu ngân", "an ninh"]),
    ],
    "thiết_kế_nghệ_thuật_giải_trí_truyền_hình_báo_chí": [
        ("video_hau_ky", "Video, quay dựng, hậu kỳ", ["video", "quay", "dựng", "editor", "hậu kỳ", "motion", "animation", "vfx",
                                                        "after effects", "nhiếp ảnh", "photographer", "chụp ảnh", "photo"]),
        ("do_hoa", "Thiết kế đồ họa", ["đồ họa", "graphic", "2d", "minh họa", "illustration", "illustrator", "logo", "banner",
                                        "photoshop", "canva"]),
        ("noi_that_kien_truc", "Nội thất, kiến trúc", ["nội thất", "interior", "kiến trúc", "architect", "architecture", "3d",
                                                         "autocad", "bản vẽ", "kết cấu", "render"]),
        ("thoi_trang_sp", "Thời trang, sản phẩm, bao bì", ["thời trang", "fashion", "rập", "product design", "bao bì", "packaging",
                                                            "trang sức"]),
        ("bao_chi", "Báo chí, biên tập, truyền hình", ["biên tập", "phóng viên", "nhà báo", "journalist", "mc", "dẫn chương trình",
                                                         "truyền hình", "báo chí", "kịch bản", "biên kịch"]),
        ("nghe_thuat", "Nghệ thuật, giải trí", ["ca sĩ", "diễn viên", "nghệ thuật", "artist", "âm nhạc", "music", "giải trí", "game"]),
        ("thiet_ke_khac", "Thiết kế khác", ["thiết kế", "design", "designer"]),
    ],
    "xây_dựng_kiến_trúc_bất_động_sản": [
        ("bat_dong_san", "Bất động sản", ["bất động sản", "bđs", "real estate", "môi giới", "nhà đất"]),
        ("du_toan", "Dự toán, QS, đấu thầu", ["dự toán", "qs", "quantity surveyor", "khối lượng", "đấu thầu"]),
        ("mep", "Cơ điện công trình (MEP)", ["cơ điện", "m e", "mep", "điện nước", "hvac"]),
        ("thiet_ke_xd", "Thiết kế kiến trúc, kết cấu", ["kiến trúc", "architect", "nội thất", "interior", "thiết kế", "kết cấu", "autocad"]),
        ("thi_cong", "Giám sát, thi công", ["giám sát", "thi công", "chỉ huy", "hiện trường", "công trình", "xây dựng", "cầu đường",
                                             "hạ tầng", "construction", "civil"]),
    ],
    "du_lịch_nhà_hàng_khách_sạn_dịch_vụ": [
        ("du_lich", "Du lịch, lữ hành", ["du lịch", "tour", "lữ hành", "travel", "hướng dẫn viên", "booking", "vé máy bay"]),
        ("khach_san", "Khách sạn, lưu trú", ["khách sạn", "hotel", "lễ tân", "buồng phòng", "resort", "homestay", "front office",
                                              "housekeeping", "hospitality"]),
        ("nha_hang", "Nhà hàng, bếp, đồ uống", ["nhà hàng", "bếp", "đầu bếp", "chef", "phục vụ", "pha chế", "barista", "bartender",
                                                 "cafe", "cà phê", "f&b", "food"]),
        ("kinh_doanh_dv", "Kinh doanh, bán dịch vụ", ["kinh doanh", "sales", "sale", "tư vấn", "đặt phòng", "yến tiệc"]),
        ("dich_vu", "Bán lẻ, làm đẹp, dịch vụ khác", ["cửa hàng", "bán hàng", "thời trang", "spa", "làm đẹp", "thẩm mỹ", "siêu thị",
                                                       "thu ngân", "dịch vụ", "giao hàng"]),
    ],
    "logistics_vận_tải_chuỗi_cung_ứng": [
        ("xnk", "Xuất nhập khẩu, hải quan", ["xuất nhập khẩu", "xnk", "import", "export", "hải quan", "customs", "chứng từ", "khai báo",
                                              "xuất khẩu", "nhập khẩu"]),
        ("mua_hang", "Mua hàng, cung ứng", ["mua hàng", "thu mua", "purchasing", "procurement", "buyer", "cung ứng", "supply chain",
                                             "vật tư", "đấu thầu", "sourcing"]),
        ("kho_bai", "Kho bãi", ["kho", "warehouse", "thủ kho", "inventory", "tồn kho"]),
        ("van_tai", "Vận tải, giao nhận", ["vận tải", "giao nhận", "giao hàng", "lái xe", "tài xế", "điều phối", "shipper", "forwarder",
                                            "freight", "bưu cục", "vận chuyển", "transport", "dispatcher", "logistics", "shipping"]),
    ],
    "kỹ_thuật_điện_điện_tử_viễn_thông": [
        ("tu_dong_hoa", "Tự động hóa", ["tự động hóa", "automation", "plc", "scada", "robot"]),
        ("vien_thong", "Viễn thông, mạng", ["viễn thông", "telecom", "mạng", "network", "cáp quang", "bts", "rf"]),
        ("dien_tu", "Điện tử, nhúng, phần cứng", ["điện tử", "electronic", "electronics", "nhúng", "embedded", "vi mạch", "pcb", "ic",
                                                     "phần cứng", "hardware", "chip", "firmware"]),
        ("dien_lanh", "Điện lạnh, cơ điện tòa nhà", ["điện lạnh", "hvac", "tòa nhà", "cơ điện", "m e", "mep", "điều hòa"]),
        ("nang_luong", "Năng lượng, điện công nghiệp", ["điện mặt trời", "năng lượng", "solar", "điện công nghiệp", "trạm biến áp",
                                                         "điện lực"]),
        ("ky_thuat_dien", "Kỹ thuật điện, lắp đặt, bảo trì", ["điện", "bảo trì", "sửa chữa", "lắp đặt", "bảo hành", "kỹ thuật",
                                                               "electrical", "technician"]),
    ],
    "giáo_dục_đào_tạo_nghiên_cứu": [
        ("mam_non", "Mầm non, tiểu học", ["mầm non", "tiểu học", "trẻ em", "bảo mẫu", "preschool", "kindergarten"]),
        ("ngoai_ngu", "Giảng dạy ngoại ngữ", ["tiếng anh", "tiếng trung", "tiếng nhật", "tiếng hàn", "tiếng đức", "ielts", "toeic",
                                               "english", "ngoại ngữ", "esl", "tesol"]),
        ("giang_day", "Giáo viên, gia sư, giảng viên", ["giáo viên", "giảng viên", "gia sư", "tutor", "tutoring", "teacher",
                                                          "lecturer", "trợ giảng", "dạy", "teaching", "instructor"]),
        ("tuyen_sinh", "Tư vấn tuyển sinh, du học", ["tuyển sinh", "du học", "tư vấn", "admission", "khóa học"]),
        ("dao_tao", "Đào tạo, học vụ", ["đào tạo", "training", "học vụ", "giáo vụ", "học thuật", "academic", "course"]),
        ("nghien_cuu", "Nghiên cứu", ["nghiên cứu", "research", "researcher"]),
    ],
    "y_tế_dược_chăm_sóc_sức_khỏe_công_nghệ_sinh_học": [
        ("nha_khoa", "Nha khoa", ["nha khoa", "nha sĩ", "dentist", "dental", "phụ tá nha"]),
        ("duoc", "Dược", ["dược", "trình dược", "nhà thuốc", "pharmacist", "pharma", "pharmacy"]),
        ("tham_my", "Thẩm mỹ, spa", ["thẩm mỹ", "spa", "làm đẹp", "beauty", "da liễu"]),
        ("dieu_duong", "Điều dưỡng, chăm sóc", ["điều dưỡng", "nurse", "nursing", "hộ lý", "chăm sóc", "caregiver", "y tá"]),
        ("kham_chua", "Bác sĩ, khám chữa bệnh", ["bác sĩ", "doctor", "physician", "phòng khám", "khám", "chẩn đoán", "xét nghiệm",
                                                 "kỹ thuật viên", "hình ảnh", "clinical", "medical"]),
        ("sinh_hoc", "Công nghệ sinh học, kiểm nghiệm", ["sinh học", "biotech", "kiểm nghiệm", "nghiên cứu", "lab", "phòng thí nghiệm",
                                                          "vi sinh"]),
        ("thiet_bi_yt", "Thiết bị y tế, kinh doanh", ["thiết bị", "kinh doanh", "bán hàng", "sales", "tư vấn"]),
    ],
    "ngôn_ngữ_dịch_thuật": [
        ("tieng_trung", "Tiếng Trung", ["tiếng trung", "chinese", "mandarin", "trung quốc"]),
        ("tieng_nhat", "Tiếng Nhật", ["tiếng nhật", "japanese", "nhật bản", "comtor", "n1", "n2"]),
        ("tieng_han", "Tiếng Hàn", ["tiếng hàn", "korean", "hàn quốc"]),
        ("tieng_anh", "Tiếng Anh", ["tiếng anh", "english"]),
    ],
    "nông_nghiệp_năng_lượng_môi_trường": [
        ("nong_nghiep", "Nông nghiệp, chăn nuôi", ["nông nghiệp", "chăn nuôi", "trồng trọt", "thú y", "agriculture", "thủy sản",
                                                     "nuôi trồng", "lâm nghiệp", "cây trồng"]),
        ("nang_luong_tt", "Năng lượng", ["năng lượng", "mặt trời", "solar", "điện gió", "energy", "điện năng"]),
        ("moi_truong", "Môi trường, xử lý nước", ["môi trường", "nước thải", "xử lý nước", "quan trắc", "environment",
                                                   "environmental", "rác thải"]),
        ("an_toan", "An toàn lao động (HSE)", ["an toàn", "hse", "ehs", "safety"]),
    ],
    "nhóm_nghề_khác": [
        ("nhap_lieu", "Nhập liệu, văn phòng", ["nhập liệu", "data entry", "văn phòng", "hồ sơ", "typing"]),
        ("bao_ve_tap_vu", "Bảo vệ, vệ sinh, tạp vụ", ["bảo vệ", "vệ sinh", "tạp vụ", "security guard", "cleaning"]),
        ("su_kien", "Sự kiện", ["sự kiện", "event"]),
    ],
}

# hình thức làm việc (thứ tự hiển thị)
WORK_TYPES = {"full_time": "Toàn thời gian", "part_time": "Bán thời gian, thời vụ", "freelance": "Freelance, cộng tác viên",
              "internship": "Thực tập"}
# cột contract_type của VietJobs -> hình thức làm việc (giá trị đầu tiên của danh sách)
VIETJOBS_WORK_TYPE = {"Toàn thời gian": "full_time", "Bán thời gian": "part_time", "Thời vụ": "part_time",
                      "Cộng tác viên": "freelance", "Thực tập": "internship"}


@lru_cache(maxsize=None)
def _patterns(category: str):
    out = []
    for slug, _, kws in SUBCATEGORIES.get(category, []):
        alt = "|".join(re.escape(k) for k in sorted(kws, key=len, reverse=True))
        out.append((slug, re.compile(rf"(?<![\w.#+])(?:{alt})(?![\w#+])", re.I)))
    return out


def subcategory(category: str | None, title: str, skills: list[str] | None = None) -> str | None:
    """Mã lĩnh vực con của tin: khớp tiêu đề trước (theo thứ tự mục trong nhóm), không khớp thì tới kỹ năng; không có -> 'khac'."""
    if not category:
        return None
    pats = _patterns(category)
    for text in (title or "", " · ".join(skills or [])):
        low = text.lower()
        for slug, rx in pats:
            if rx.search(low):
                return slug
    return OTHER


def subcategory_name(category: str | None, slug: str | None) -> str | None:
    if not slug:
        return None
    if slug == OTHER:
        return OTHER_NAME
    return next((n for s, n, _ in SUBCATEGORIES.get(category or "", []) if s == slug), None)


def work_type_vietjobs(contract_type) -> str | None:
    """contract_type VietJobs là danh sách ('Toàn thời gian', 'Bán thời gian'...) -> hình thức đầu tiên nhận ra được."""
    for v in list(contract_type if contract_type is not None else []):
        if (w := VIETJOBS_WORK_TYPE.get(str(v).strip())):
            return w
    return None
