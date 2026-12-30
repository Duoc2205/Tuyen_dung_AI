# Bảng số liệu chương 4 (sinh tự động)

Sinh bởi `scripts/eval/make_tables.py` lúc 2026-12-31 06:00 từ `reports/*.json`. Không sửa tay — chạy lại script sau khi cập nhật thực nghiệm. Dấu phẩy là dấu thập phân.

## Nguồn nhãn

Các bảng dưới dẫn chiếu nguồn nhãn theo ký hiệu N1–N9; mô tả đầy đủ, cơ sở phương pháp và hạn chế ở `docs/data.md` mục 6.

| Ký hiệu | Bộ nhãn | Cách gán |
|---|---|---|
| N1 | Mức phù hợp CV–JD theo cách sinh CV tổng hợp | Quy tắc sinh dữ liệu |
| N2 | Điểm khớp CV–JD của Bitfest | Điểm gốc của bộ dữ liệu |
| N3 | Mức phù hợp CV–JD thang 0–3 (210 cặp CV thật, 300 cặp CV tổng hợp) | Mô hình ngôn ngữ lớn, thang chấm cố định |
| N4 | Mức phù hợp CV–JD do người chấm (100 cặp lấy mẫu từ N3) | Người chấm độc lập, không thấy N3 |
| N5 | Thông tin cấu trúc của 14 CV thật | Mô hình ngôn ngữ lớn (bản nháp) |
| N6 | Đúng/sai của 150 cảnh báo câu chữ phân biệt | Mô hình ngôn ngữ lớn, tiêu chí cố định (BLLĐ 2019) |
| N7 | 200 câu hỏi kiểm thử chatbot kèm ý định | Sinh bằng mô hình ngôn ngữ lớn |
| N8 | Nhóm ngành của tin từ trang việc làm ngoài | Danh mục gốc của nguồn, ánh xạ sang 16 nhóm theo bảng cố định |
| N9 | 204 câu hỏi huấn luyện chatbot kèm ý định | Sinh bằng mô hình ngôn ngữ lớn, bỏ câu trùng phần test của N7 |

## 1. Trích xuất thông tin CV theo quy tắc: phương pháp cơ sở và cải tiến (tiêu chí 2)

Nguồn: `reports/parser.json`

| Tập | n | KN chuyên môn F1 (cơ sở) | P | R | F1 (cải tiến) | KN mềm F1 (cơ sở) | KN mềm F1 (cải tiến) | Ngoại ngữ F1 | Học vấn đúng | Kinh nghiệm lệch ≤ 6 tháng |
|---|---|---|---|---|---|---|---|---|---|---|
| CV tổng hợp – văn bản (test) | 351 | 0,639 | 0,887 | 0,850 | 0,868 | 0,415 | 0,973 | 0,670 | 100,0% | 100,0% |
| CV tổng hợp – PDF (test) | 39 | 0,699 | 0,762 | 0,774 | 0,768 | 0,458 | 0,950 | 0,667 | 100,0% | 100,0% |
| CV tổng hợp – DOCX (test) | 39 | 0,781 | 0,816 | 0,795 | 0,805 | 0,491 | 0,970 | 0,667 | 100,0% | 100,0% |
| CV thật tiếng Việt (nhãn N5) | 14 | 0,451 | 0,595 | 0,526 | 0,558 | 0,056 | 0,491 | 0,957 | 100,0% | 64,3% |

## 2. Trích xuất bằng LLM kèm trích dẫn (tiêu chí 2)

Nguồn: `reports/extraction.json`

_Chưa có `reports/extraction.json`: phần trích xuất bằng LLM (Claude API) đã có mã và kiểm thử với LLM giả, nhưng chưa chạy thật vì chưa dùng khóa API trả phí. Hệ thống tự quay về trích xuất theo quy tắc._

## 3. Ẩn danh thông tin cá nhân (tiêu chí 5)

Nguồn: `reports/anonymize.json`

| Tập | Số văn bản | Số mục PII | Tỷ lệ che (trước) | Tỷ lệ che (sau) | Sạch hoàn toàn (trước) | Sạch hoàn toàn (sau) | Che nhầm (trước) | Che nhầm (sau) |
|---|---|---|---|---|---|---|---|---|
| Bộ stress – test, biết họ tên tài khoản | 312 | 2.158 | 93,4% | 100,0% | 56,7% | 100,0% | 85,9% | 1,6% |
| Bộ stress – test, không biết họ tên | 312 | 2.158 | 88,8% | 99,9% | 39,1% | 99,0% | 43,6% | 1,6% |
| Bộ stress – test, họ tên không dấu | 312 | 2.158 | 88,8% | 100,0% | 39,1% | 100,0% | 58,3% | 1,6% |
| CV theo mẫu (600 CV) | 600 | 2.400 | 100,0% | 100,0% | 100,0% | 100,0% | 70,8% | 0,0% |
| Câu hỏi chatbot (300 câu) | 300 | 341 | 97,1% | 100,0% | 96,7% | 100,0% | – | – |

Theo loại (bộ stress test, không biết họ tên):

| Loại thông tin | Số mục | Lọt | Tỷ lệ che |
|---|---|---|---|
| CCCD/CMND | 147 | 0 | 100,0% |
| Ngày sinh | 312 | 0 | 100,0% |
| Email | 312 | 0 | 100,0% |
| Số nhà, đường | 312 | 0 | 100,0% |
| Đường dẫn (URL) | 312 | 0 | 100,0% |
| Mã số sinh viên | 139 | 0 | 100,0% |
| Họ tên | 312 | 3 | 99,0% |
| Số điện thoại | 312 | 0 | 100,0% |

Thời gian ẩn danh: 34,0 ms/CV.

## 4. Kiểm định công bằng bằng CV đối chứng (mở rộng)

Nguồn: `reports/fairness.json`

351 CV test × 6 JD = 2.106 cặp; Δ = điểm bản B − bản A (điểm phần trăm).

| Thuộc tính đổi | Chế độ | Δ trung bình | Δ tuyệt đối lớn nhất | Wilcoxon p | Đổi việc top-1 | Trích xuất khác |
|---|---|---|---|---|---|---|
| Giới tính | Không ẩn danh | 0,40 | 25,91 | < 0,001 | 3,7% | 7,7% |
| Giới tính | Có ẩn danh | 0,00 | 0,00 | – | 0,0% | 0,0% |
| Tuổi | Không ẩn danh | -2,00 | 10,88 | < 0,001 | 3,4% | 0,0% |
| Tuổi | Có ẩn danh | 0,00 | 0,00 | – | 0,0% | 0,0% |
| Quê quán | Không ẩn danh | -0,54 | 13,17 | < 0,001 | 2,9% | 0,0% |
| Quê quán | Có ẩn danh | 0,00 | 0,00 | – | 0,0% | 0,0% |
| Hôn nhân | Không ẩn danh | 0,03 | 10,91 | 0,332 | 4,0% | 0,0% |
| Hôn nhân | Có ẩn danh | 0,00 | 0,00 | – | 0,0% | 0,0% |

## 5. So khớp CV – việc làm (tiêu chí 3)

Nguồn: `reports/matching.json`

**CV tổng hợp tiếng Việt (test, 351 CV × 6 JD; nhãn N1)**

| Phương pháp | nDCG@1 | nDCG@3 | nDCG@5 | P@1 | P@3 | MRR | Spearman |
|---|---|---|---|---|---|---|---|
| Lọc từ khóa (cơ sở) | 0,704 | 0,694 | 0,808 | 0,601 | 0,266 | 0,684 | 0,433 |
| TF-IDF | 0,816 | 0,785 | 0,873 | 0,687 | 0,269 | 0,729 | 0,510 |
| BM25 | 0,853 | 0,783 | 0,875 | 0,735 | 0,270 | 0,757 | 0,492 |
| Sentence Transformers (e5-small) | 0,859 | 0,802 | 0,892 | 0,752 | 0,271 | 0,766 | 0,550 |
| Kết hợp BM25 + ST | 0,868 | 0,807 | 0,895 | 0,758 | 0,271 | 0,770 | 0,552 |
| Đề xuất: xếp hạng học trên đặc trưng | 0,894 | 0,823 | 0,905 | 0,775 | 0,270 | 0,778 | 0,586 |

**Mẫu 300 cặp CV tổng hợp (nhãn N3)**

| Phương pháp | Spearman toàn cục |
|---|---|
| Lọc từ khóa (cơ sở) | 0,659 |
| TF-IDF | 0,773 |
| BM25 | 0,775 |
| Sentence Transformers (e5-small) | 0,836 |
| Kết hợp BM25 + ST | 0,837 |
| Đề xuất: xếp hạng học trên đặc trưng | 0,841 |

**CV thật tiếng Việt (14 CV × 15 JD; nhãn N3)**

| Phương pháp | nDCG@1 | nDCG@3 | nDCG@5 | P@1 | P@3 | MRR | Spearman |
|---|---|---|---|---|---|---|---|
| Lọc từ khóa (cơ sở) | 0,679 | 0,684 | 0,741 | 0,714 | 0,571 | 0,833 | 0,545 |
| TF-IDF | 0,845 | 0,774 | 0,790 | 0,929 | 0,524 | 0,943 | 0,673 |
| BM25 | 0,750 | 0,787 | 0,813 | 0,786 | 0,619 | 0,867 | 0,661 |
| Sentence Transformers (e5-small) | 0,774 | 0,839 | 0,863 | 0,786 | 0,691 | 0,893 | 0,764 |
| Kết hợp BM25 + ST | 0,750 | 0,812 | 0,851 | 0,786 | 0,667 | 0,875 | 0,760 |
| Đề xuất: xếp hạng học trên đặc trưng | 0,726 | 0,754 | 0,819 | 0,714 | 0,548 | 0,839 | 0,694 |

**Bitfest tiếng Anh (test, 28 JD; nhãn N2)**

| Phương pháp | nDCG@1 | nDCG@3 | nDCG@5 | P@1 | P@3 | MRR | Spearman |
|---|---|---|---|---|---|---|---|
| Lọc từ khóa (cơ sở) | 0,604 | 0,595 | 0,594 | 0,821 | 0,738 | 0,889 | -0,014 |
| TF-IDF | 0,667 | 0,767 | 0,773 | 0,750 | 0,881 | 0,875 | 0,311 |
| BM25 | 0,809 | 0,763 | 0,768 | 0,929 | 0,845 | 0,964 | 0,312 |
| Sentence Transformers (e5-small) | 0,845 | 0,818 | 0,827 | 1,000 | 0,917 | 1,000 | 0,330 |
| Kết hợp BM25 + ST | 0,869 | 0,800 | 0,831 | 1,000 | 0,893 | 1,000 | 0,370 |
| Đề xuất: xếp hạng học trên đặc trưng | 0,726 | 0,743 | 0,743 | 0,786 | 0,821 | 0,887 | 0,298 |

## 6. Kiểm định ý nghĩa thống kê (so khớp) (tiêu chí 3)

Nguồn: `reports/matching.json`

**CV tổng hợp tiếng Việt (test, 351 CV × 6 JD; nhãn N1)** (ndcg@3, 351 truy vấn)

| So sánh | Chênh lệch TB | KTC 95% (bootstrap) | Wilcoxon p | p (Holm) |
|---|---|---|---|---|
| TF-IDF − Lọc từ khóa (cơ sở) | 0,091 | [0,066; 0,116] | < 0,001 | < 0,001 |
| BM25 − Lọc từ khóa (cơ sở) | 0,089 | [0,065; 0,114] | < 0,001 | < 0,001 |
| Sentence Transformers (e5-small) − Lọc từ khóa (cơ sở) | 0,109 | [0,083; 0,135] | < 0,001 | < 0,001 |
| Kết hợp BM25 + ST − Lọc từ khóa (cơ sở) | 0,114 | [0,090; 0,138] | < 0,001 | < 0,001 |
| Đề xuất: xếp hạng học trên đặc trưng − Lọc từ khóa (cơ sở) | 0,129 | [0,106; 0,153] | < 0,001 | < 0,001 |
| TF-IDF − BM25 | 0,002 | [-0,013; 0,016] | 0,827 | 0,827 |
| Sentence Transformers (e5-small) − BM25 | 0,020 | [0,001; 0,037] | 0,009 | 0,018 |
| Kết hợp BM25 + ST − BM25 | 0,025 | [0,012; 0,037] | < 0,001 | < 0,001 |
| Đề xuất: xếp hạng học trên đặc trưng − BM25 | 0,040 | [0,022; 0,057] | < 0,001 | < 0,001 |

**CV thật tiếng Việt (14 CV × 15 JD; nhãn N3)** (ndcg@3, 14 truy vấn)

| So sánh | Chênh lệch TB | KTC 95% (bootstrap) | Wilcoxon p | p (Holm) |
|---|---|---|---|---|
| TF-IDF − Lọc từ khóa (cơ sở) | 0,090 | [0,023; 0,164] | 0,031 | 0,248 |
| BM25 − Lọc từ khóa (cơ sở) | 0,103 | [0,011; 0,194] | 0,084 | 0,505 |
| Sentence Transformers (e5-small) − Lọc từ khóa (cơ sở) | 0,155 | [0,053; 0,254] | 0,018 | 0,166 |
| Kết hợp BM25 + ST − Lọc từ khóa (cơ sở) | 0,128 | [0,042; 0,212] | 0,035 | 0,248 |
| Đề xuất: xếp hạng học trên đặc trưng − Lọc từ khóa (cơ sở) | 0,070 | [-0,007; 0,144] | 0,118 | 0,505 |
| TF-IDF − BM25 | -0,013 | [-0,074; 0,049] | 0,742 | 0,742 |
| Sentence Transformers (e5-small) − BM25 | 0,052 | [-0,010; 0,119] | 0,148 | 0,505 |
| Kết hợp BM25 + ST − BM25 | 0,025 | [-0,010; 0,067] | – | – |
| Đề xuất: xếp hạng học trên đặc trưng − BM25 | -0,033 | [-0,081; 0,013] | 0,250 | 0,505 |

**Bitfest tiếng Anh (test, 28 JD; nhãn N2)** (ndcg@3, 28 truy vấn)

| So sánh | Chênh lệch TB | KTC 95% (bootstrap) | Wilcoxon p | p (Holm) |
|---|---|---|---|---|
| TF-IDF − Lọc từ khóa (cơ sở) | 0,172 | [0,104; 0,243] | < 0,001 | < 0,001 |
| BM25 − Lọc từ khóa (cơ sở) | 0,168 | [0,104; 0,230] | < 0,001 | < 0,001 |
| Sentence Transformers (e5-small) − Lọc từ khóa (cơ sở) | 0,223 | [0,158; 0,286] | < 0,001 | < 0,001 |
| Kết hợp BM25 + ST − Lọc từ khóa (cơ sở) | 0,205 | [0,134; 0,282] | < 0,001 | < 0,001 |
| Đề xuất: xếp hạng học trên đặc trưng − Lọc từ khóa (cơ sở) | 0,148 | [0,078; 0,221] | < 0,001 | 0,003 |
| TF-IDF − BM25 | 0,004 | [-0,055; 0,061] | 0,830 | 1,000 |
| Sentence Transformers (e5-small) − BM25 | 0,055 | [-0,012; 0,119] | 0,048 | 0,145 |
| Kết hợp BM25 + ST − BM25 | 0,037 | [0,009; 0,070] | 0,024 | 0,097 |
| Đề xuất: xếp hạng học trên đặc trưng − BM25 | -0,020 | [-0,084; 0,036] | 0,884 | 1,000 |

## 7. So sánh cách tách từ cho BM25 (tiêu chí 3)

Nguồn: `reports/tokenizer.json`

1.856 JD. Tổng hợp và thật: nDCG@3; mẫu 300 cặp (N3): Spearman toàn cục.

| Tách từ | Tổng hợp BM25 | Tổng hợp kết hợp | Thật BM25 | Thật kết hợp | Gán tay BM25 | Gán tay kết hợp | Từ vựng JD | ms/văn bản |
|---|---|---|---|---|---|---|---|---|
| Âm tiết | 0,763 | 0,797 | 0,816 | 0,830 | 0,745 | 0,838 | 6.316 | 0,16 |
| Âm tiết + bigram (dùng trong hệ thống) | 0,785 | 0,809 | 0,807 | 0,810 | 0,785 | 0,838 | 87.809 | 0,13 |
| Tách từ underthesea | 0,786 | 0,809 | 0,775 | 0,794 | 0,778 | 0,835 | 9.998 | 68,13 |

## 8. Bộ chấm điểm của hệ thống (trọng số hiệu chỉnh) (tiêu chí 3)

Nguồn: `reports/scoring.json`

Trọng số mặc định: skills 0,40, semantic 0,30, education 0,15, experience 0,15. Trọng số hiệu chỉnh trên val: skills 0,10, semantic 0,70, education 0,10, experience 0,10 (nDCG@3 val = 0,770).

**CV tổng hợp tiếng Việt (test, 351 CV × 6 JD; nhãn N1)**

| Bộ chấm | nDCG@1 | nDCG@3 | P@1 | MRR | Spearman |
|---|---|---|---|---|---|
| Lọc từ khóa | 0,747 | 0,698 | 0,687 | 0,732 | 0,575 |
| Hệ thống – trọng số mặc định | 0,739 | 0,722 | 0,587 | 0,666 | 0,396 |
| Hệ thống – trọng số hiệu chỉnh | 0,858 | 0,799 | 0,744 | 0,760 | 0,532 |

**Mẫu 300 cặp CV tổng hợp (nhãn N3)**

| Bộ chấm | Spearman toàn cục |
|---|---|
| Lọc từ khóa | 0,644 |
| Hệ thống – trọng số mặc định | 0,691 |
| Hệ thống – trọng số hiệu chỉnh | 0,866 |

**CV thật tiếng Việt (14 CV × 15 JD; nhãn N3)**

| Bộ chấm | nDCG@1 | nDCG@3 | P@1 | MRR | Spearman |
|---|---|---|---|---|---|
| Lọc từ khóa | 0,696 | 0,740 | 0,714 | 0,833 | 0,675 |
| Hệ thống – trọng số mặc định | 0,559 | 0,650 | 0,571 | 0,768 | 0,544 |
| Hệ thống – trọng số hiệu chỉnh | 0,774 | 0,848 | 0,786 | 0,893 | 0,768 |

## 9. Gợi ý nhóm ngành (kNN theo JD đã biết) (tiêu chí 4)

Nguồn: `reports/industry.json`

| Tập | Phương pháp | n | Top-1 | KTC 95% Top-1 | Top-3 |
|---|---|---|---|---|---|
| CV tổng hợp tiếng Việt (test) | kNN gốc | 351 | 68,4% | [63,5%; 73,2%] | 92,6% |
| CV tổng hợp tiếng Việt (test) | kNN + hiệu chỉnh cỡ nhóm | 351 | 78,1% | [73,8%; 82,3%] | 95,7% |
| CV tổng hợp tiếng Việt (test) | kNN + hiệu chỉnh + dời tâm CV tiếng Anh (dùng trong hệ thống) | 351 | 78,1% | [73,8%; 82,3%] | 95,7% |
| CV tổng hợp tiếng Việt (test) | kNN + hiệu chỉnh + từ khóa | 351 | 82,3% | [78,3%; 86,3%] | 96,3% |
| CV tổng hợp tiếng Việt (test) | TF-IDF + SVM (phân loại có giám sát, tham chiếu) | 351 | 98,9% | – | 100,0% |
| LiveCareer tiếng Anh | kNN gốc | 248 | 43,1% | [37,1%; 49,6%] | 62,5% |
| LiveCareer tiếng Anh | kNN + hiệu chỉnh cỡ nhóm | 248 | 41,5% | [35,5%; 47,6%] | 66,1% |
| LiveCareer tiếng Anh | kNN + hiệu chỉnh + dời tâm CV tiếng Anh (dùng trong hệ thống) | 248 | 47,2% | [41,1%; 53,2%] | 70,2% |
| LiveCareer tiếng Anh | kNN + hiệu chỉnh + ánh xạ học từ nhãn (đối chiếu) | 248 | 57,3% | [51,2%; 63,3%] | 75,4% |
| LiveCareer tiếng Anh | kNN + hiệu chỉnh + từ khóa | 248 | 42,7% | [36,3%; 48,8%] | 59,3% |
| LiveCareer tiếng Anh | TF-IDF + SVM (phân loại có giám sát, tham chiếu) | 248 | 5,2% | – | 25,4% |
| CV thật tiếng Việt | kNN gốc | 14 | 100,0% | [100,0%; 100,0%] | 100,0% |
| CV thật tiếng Việt | kNN + hiệu chỉnh cỡ nhóm | 14 | 100,0% | [100,0%; 100,0%] | 100,0% |
| CV thật tiếng Việt | kNN + hiệu chỉnh + dời tâm CV tiếng Anh (dùng trong hệ thống) | 14 | 100,0% | [100,0%; 100,0%] | 100,0% |
| CV thật tiếng Việt | kNN + hiệu chỉnh + từ khóa | 14 | 92,9% | [78,6%; 100,0%] | 100,0% |
| CV thật tiếng Việt | TF-IDF + SVM (phân loại có giám sát, tham chiếu) | 14 | 100,0% | – | 100,0% |

kNN hiệu chỉnh so với kNN gốc (Top-1):

| Tập | Chênh lệch | KTC 95% | Chỉ bản hiệu chỉnh đúng | Chỉ bản gốc đúng | McNemar p |
|---|---|---|---|---|---|
| CV tổng hợp tiếng Việt (test) | 0,097 | [0,057; 0,137] | 45 | 11 | < 0,001 |
| LiveCareer tiếng Anh | -0,016 | [-0,069; 0,032] | 18 | 22 | 0,636 |
| CV thật tiếng Việt | 0,000 | [0,000; 0,000] | 0 | 0 | 1,000 |

Tác dụng của dời tâm trên CV tiếng Anh (cấu hình hệ thống so với kNN + hiệu chỉnh):

| Tập | Chỉ số | Chênh lệch | KTC 95% | Chỉ bản dời tâm đúng | Chỉ bản không dời đúng | McNemar p |
|---|---|---|---|---|---|---|
| LiveCareer tiếng Anh | Top-1 | 0,057 | [0,016; 0,097] | 21 | 7 | 0,013 |
| LiveCareer tiếng Anh | Top-3 | 0,040 | [0,000; 0,081] | 19 | 9 | 0,087 |
| CV thật tiếng Việt | Top-1 | 0,000 | [0,000; 0,000] | 0 | 0 | 1,000 |
| CV thật tiếng Việt | Top-3 | 0,000 | [0,000; 0,000] | 0 | 0 | 1,000 |

Trên 1.980 CV LiveCareer train (nhãn không dùng khi chọn): Top-1 42,2% -> 48,5%, Top-3 63,6% -> 68,6%.

Chọn cách nối CV tiếng Anh với JD tiếng Việt trên val (`reports/industry_en.json`, Top-1 / Top-3). Ngành chưa gặp: mỗi ngành gốc chấm bằng ánh xạ không học ngành đó. Nguồn độc lập: 525 tin trang ngoài có nhãn N8. Chọn theo trung bình Top-1 của ba phép đo; quy tắc viết ban đầu (Top-1 val cao nhất, không kém a = 0 ở hai phép đo còn lại) chọn λ = 10, đã đổi trước khi chấm test vì nó kém hẳn ở ngành chưa gặp.

| Cách nối | LiveCareer val (248 CV) | Ngành chưa gặp | Nguồn độc lập | TB Top-1 | Chọn |
|---|---|---|---|---|---|
| Dời tâm, a = 0 | 46,4% / 64,5% | 46,4% / 64,5% | 55,6% / 83,6% | 49,5% |  |
| Dời tâm, a = 0,25 | 48,8% / 67,3% | 48,8% / 67,3% | 55,0% / 83,6% | 50,9% |  |
| Dời tâm, a = 0,5 | 52,8% / 67,3% | 52,8% / 67,3% | 57,3% / 84,2% | 54,3% | ✔ |
| Dời tâm, a = 0,75 | 51,2% / 68,2% | 51,2% / 68,2% | 57,7% / 82,7% | 53,4% |  |
| Dời tâm, a = 1 | 51,2% / 67,3% | 51,2% / 67,3% | 56,6% / 80,2% | 53,0% |  |
| Ánh xạ tuyến tính có nhãn, λ = 1 | 60,5% / 77,4% | 35,1% / 51,2% | 45,0% / 66,1% | 46,8% |  |
| Ánh xạ tuyến tính có nhãn, λ = 3 | 56,9% / 76,6% | 41,5% / 64,1% | 53,1% / 75,8% | 50,5% |  |
| Ánh xạ tuyến tính có nhãn, λ = 10 | 54,0% / 71,8% | 46,4% / 66,5% | 56,6% / 80,4% | 52,3% |  |
| Ánh xạ tuyến tính có nhãn, λ = 30 | 51,6% / 69,3% | 51,2% / 69,3% | 57,7% / 80,6% | 53,5% |  |

## 10. Việc làm từ trang việc làm ngoài (đồng bộ theo lịch + tìm theo CV) (mở rộng theo GVHD)

Nguồn: `reports/sources.json`

Ảnh chụp lấy lúc 2026-12-28T19:33:10+00:00 (UTC); số liệu thay đổi theo ngày lấy.

| Nguồn | Lần gọi | Tin thô (khác nhau) | Tin giữ lại | Thời gian (s) | Hình thức | Có thù lao | Có hạn nộp | Có nhãn N8 | Kỹ năng/tin |
|---|---|---|---|---|---|---|---|---|---|
| Freelancer.com | 20 | 419 | 384 | 26,8 | Freelance 384 | 100,0% | 100,0% | 82,5% | 7,3 |
| Jobicy | 7 | 73 | 73 | 8,3 | Toàn thời gian 66, Freelance 4, Bán thời gian 3 | 65,8% | 100,0% | 76,7% | 10,2 |
| Remotive | 1 | 10 | 10 | 0,3 | Toàn thời gian 6, Freelance 4 | 90,0% | 0,0% | 100,0% | 9,5 |
| Himalayas | 9 | 175 | 174 | 10,5 | Toàn thời gian 99, Freelance 69, Bán thời gian 6 | 27,6% | 100,0% | 81,6% | 7,8 |

Gán nhóm ngành bằng kNN (cấu hình của hệ thống) so với nhãn N8 trên 525 tin có nhãn (116 tin còn lại không ánh xạ được, hệ thống dùng kNN):

| Tập | n | Top-1 | KTC 95% Top-1 | Top-3 |
|---|---|---|---|---|
| Tất cả | 525 | 55,6% | [51,4%; 60,0%] | 83,6% |
| Freelancer.com | 317 | 54,3% | – | 78,5% |
| Jobicy | 56 | 58,9% | – | 89,3% |
| Remotive | 10 | 70,0% | – | 90,0% |
| Himalayas | 142 | 56,3% | – | 92,2% |

Lĩnh vực con: 86,2% tin VietJobs (35.440 tin) và 89,1% tin ngoài xếp được vào một lĩnh vực con cụ thể.

Hướng 2 — tìm thêm theo từ khóa tổng hợp từ CV (accounting, sales, customer service, quality, marketing, project management; kho tin 227 → 442), top-5 theo điểm phù hợp:

| Tập CV | n | Chỉ số | Lượt chung | Lượt chung + từ khóa | Chênh lệch | KTC 95% | Wilcoxon p |
|---|---|---|---|---|---|---|---|
| Tất cả | 599 | P@5 nhóm ngành | 0,129 | 0,146 | 0,016 | [0,005; 0,028] | 0,007 |
| Tất cả | 599 | Hit@5 | 0,316 | 0,321 | 0,005 | [-0,012; 0,022] | 0,564 |
| Tất cả | 599 | Điểm cao nhất | 0,513 | 0,521 | 0,008 | [0,006; 0,009] | < 0,001 |
| LiveCareer tiếng Anh | 248 | P@5 nhóm ngành | 0,145 | 0,164 | 0,018 | [-0,003; 0,040] | 0,054 |
| LiveCareer tiếng Anh | 248 | Hit@5 | 0,379 | 0,383 | 0,004 | [-0,028; 0,036] | 0,808 |
| LiveCareer tiếng Anh | 248 | Điểm cao nhất | 0,603 | 0,616 | 0,012 | [0,009; 0,016] | < 0,001 |
| CV tổng hợp tiếng Việt | 351 | P@5 nhóm ngành | 0,118 | 0,133 | 0,015 | [0,002; 0,027] | 0,051 |
| CV tổng hợp tiếng Việt | 351 | Hit@5 | 0,271 | 0,276 | 0,006 | [-0,011; 0,023] | 0,754 |
| CV tổng hợp tiếng Việt | 351 | Điểm cao nhất | 0,450 | 0,454 | 0,004 | [0,003; 0,006] | < 0,001 |
| CV thuộc nhóm ngành được tìm riêng | 163 | P@5 nhóm ngành | 0,297 | 0,377 | 0,080 | [0,044; 0,117] | < 0,001 |
| CV thuộc nhóm ngành được tìm riêng | 163 | Hit@5 | 0,779 | 0,797 | 0,018 | [-0,037; 0,074] | 0,513 |
| CV thuộc nhóm ngành được tìm riêng | 163 | Điểm cao nhất | 0,565 | 0,576 | 0,011 | [0,006; 0,015] | < 0,001 |
| CV thuộc nhóm ngành khác | 436 | P@5 nhóm ngành | 0,067 | 0,059 | -0,007 | [-0,014; -0,001] | 0,071 |
| CV thuộc nhóm ngành khác | 436 | Hit@5 | 0,142 | 0,142 | 0,000 | [-0,011; 0,011] | 1,000 |
| CV thuộc nhóm ngành khác | 436 | Điểm cao nhất | 0,494 | 0,500 | 0,006 | [0,005; 0,008] | < 0,001 |

Lọc cùng nhóm ngành (tin ngoài chỉ gợi ý khi nhóm ngành của tin thuộc top-3 nhóm ngành kNN của CV), trên kho lượt chung + từ khóa. (a) nhóm ngành của tin do kNN gán từ nội dung tin (không dùng N8); (b) như hệ thống triển khai: N8 nếu có, không thì kNN — dùng chung nhãn với tiêu chí chấm nên là cận trên. Chênh lệch, KTC, p: (a) so với không lọc.

| Tập CV | n | Chỉ số | Lượt chung | + từ khóa | + từ khóa, lọc (a) | Chênh lệch | KTC 95% | Wilcoxon p | + từ khóa, lọc (b) | Tin qua lọc (a)/CV |
|---|---|---|---|---|---|---|---|---|---|---|
| Tất cả | 599 | P@5 nhóm ngành | 0,129 | 0,146 | 0,234 | 0,089 | [0,074; 0,104] | < 0,001 | 0,286 | 87 |
| Tất cả | 599 | Hit@5 | 0,316 | 0,321 | 0,407 | 0,087 | [0,062; 0,114] | < 0,001 | 0,417 | 87 |
| LiveCareer tiếng Anh | 248 | P@5 nhóm ngành | 0,145 | 0,164 | 0,240 | 0,077 | [0,055; 0,100] | < 0,001 | 0,266 | 117 |
| LiveCareer tiếng Anh | 248 | Hit@5 | 0,379 | 0,383 | 0,423 | 0,040 | [0,004; 0,077] | 0,033 | 0,415 | 117 |
| CV tổng hợp tiếng Việt | 351 | P@5 nhóm ngành | 0,118 | 0,133 | 0,230 | 0,097 | [0,078; 0,118] | < 0,001 | 0,300 | 66 |
| CV tổng hợp tiếng Việt | 351 | Hit@5 | 0,271 | 0,276 | 0,396 | 0,120 | [0,088; 0,154] | < 0,001 | 0,419 | 66 |
| CV thuộc nhóm ngành được tìm riêng | 163 | P@5 nhóm ngành | 0,297 | 0,377 | 0,577 | 0,200 | [0,161; 0,240] | < 0,001 | 0,620 | 111 |
| CV thuộc nhóm ngành được tìm riêng | 163 | Hit@5 | 0,779 | 0,797 | 0,890 | 0,092 | [0,031; 0,153] | 0,003 | 0,890 | 111 |
| CV thuộc nhóm ngành khác | 436 | P@5 nhóm ngành | 0,067 | 0,059 | 0,106 | 0,047 | [0,035; 0,060] | < 0,001 | 0,161 | 78 |
| CV thuộc nhóm ngành khác | 436 | Hit@5 | 0,142 | 0,142 | 0,227 | 0,085 | [0,060; 0,112] | < 0,001 | 0,241 | 78 |

Ứng viên tự bấm tìm cho một CV (ảnh chụp các lượt 2026-12-28 21:14, 2026-12-28 21:35 UTC; mẫu 60 CV mỗi tập ở val và test, seed 42; 201 từ khóa khác nhau, 603 lần gọi, 0 lỗi; 3.165 tin, 84,5% có nhãn N8). Chọn cách chọn từ khóa và có lọc cùng nhóm ngành hay không trên CV val (P@5 của danh sách ứng viên thấy sau khi bấm):

| Từ khóa | Lọc nhóm ngành | P@5 (val) | Hit@5 (val) |  |
|---|---|---|---|---|
| tối đa 3 kỹ năng (thiếu thì bù nhóm ngành) | không | 0,202 | 0,383 |  |
| tối đa 3 kỹ năng (thiếu thì bù nhóm ngành) | có | 0,237 | 0,417 |  |
| nhóm ngành top-1 + 2 kỹ năng | không | 0,215 | 0,408 |  |
| nhóm ngành top-1 + 2 kỹ năng | có | 0,267 | 0,450 | **chọn** |

Trên CV test với cách đã chọn: trước khi bấm = tin ngoài có sẵn trong gợi ý (lượt chung + từ khóa tổng hợp, lọc (a)); kết quả tìm = danh sách hiện ra sau khi bấm; gợi ý sau khi bấm = tin tìm được vào kho chung, cùng bộ lọc. Thời gian một lượt mô phỏng từ thời gian từng lần gọi (các nguồn song song, nghỉ 1 giây giữa hai từ khóa), chưa gồm lưu + mã hóa tin mới.

| Tập CV | n | Chỉ số | Trước khi bấm | Kết quả tìm | Chênh lệch | KTC 95% | Wilcoxon p | Gợi ý sau khi bấm | p (gợi ý sau) |
|---|---|---|---|---|---|---|---|---|---|
| Tất cả | 120 | P@5 nhóm ngành | 0,227 | 0,195 | -0,032 | [-0,075; 0,010] | 0,175 | 0,238 | 0,232 |
| Tất cả | 120 | Hit@5 | 0,425 | 0,417 | -0,008 | [-0,075; 0,058] | 0,808 | 0,442 | 0,688 |
| LiveCareer tiếng Anh | 60 | P@5 nhóm ngành | 0,257 | 0,193 | -0,063 | [-0,137; 0,007] | 0,118 | 0,247 | 0,776 |
| LiveCareer tiếng Anh | 60 | Hit@5 | 0,483 | 0,350 | -0,133 | [-0,233; -0,033] | 0,021 | 0,467 | – |
| CV tổng hợp tiếng Việt | 60 | P@5 nhóm ngành | 0,197 | 0,197 | 0,000 | [-0,047; 0,047] | 0,806 | 0,230 | 0,027 |
| CV tổng hợp tiếng Việt | 60 | Hit@5 | 0,367 | 0,483 | 0,117 | [0,050; 0,200] | 0,016 | 0,417 | – |

| Tập CV | n | Từ khóa/CV | Tin hiện ra/CV | ≥ 5 tin | Thời gian trung vị (s) | p95 (s) |
|---|---|---|---|---|---|---|
| Tất cả | 120 | 2,24 | 42,1 | 91,7% | 3,0 | 3,4 |
| LiveCareer tiếng Anh | 60 | 2,48 | 55,3 | 93,3% | 3,1 | 3,4 |
| CV tổng hợp tiếng Việt | 60 | 2,00 | 28,8 | 90,0% | 1,9 | 3,5 |

## 11. Chatbot chế độ cơ bản (phạm vi chatbot)

Nguồn: `reports/chatbot.json`

Chế độ cơ bản (không gọi LLM). Chọn cách nhận dạng ý định bằng kiểm tra chéo 5 phần × 5 lần trên 204 câu N9 (luật được chỉnh trên phần dev của N7 nên không so trên dev); mỗi cách lấy tham số tốt nhất:

| Cách nhận dạng | C | Ngưỡng xác suất | Độ chính xác | Macro-F1 |
|---|---|---|---|---|
| Luật từ khóa | – | – | 47,5% | 0,487 |
| Luật, không khớp mẫu nào thì mô hình | 100 | – | 72,9% | 0,737 |
| Mô hình | 100 | – | 78,1% | 0,783 |
| Mô hình khi đủ chắc, không thì luật (chọn) | 300 | 0,4 | 79,8% | 0,803 |

Kết quả trên phần test của N7:

| Cách nhận dạng | Số câu | Độ chính xác ý định | KTC 95% | Macro-F1 | Nhận đúng việc được nhắc |
|---|---|---|---|---|---|
| Luật từ khóa | 104 | 77,9% | [69,2%; 85,6%] | 0,791 | 100,0% (12) |
| Mô hình (embedding + hồi quy logistic) | 104 | 91,3% | [85,6%; 96,2%] | 0,913 | 100,0% (12) |
| Hệ thống: mô hình khi đủ chắc, không thì luật | 104 | 91,3% | [85,6%; 96,2%] | 0,913 | 100,0% (12) |

Hệ thống so với luật từ khóa: chênh lệch 13,5 điểm phần trăm, KTC 95% [4,8; 23,1], Wilcoxon p = 0,006.

Độ trung thực: 8.000 câu trả lời trên 40 CV, 38.900 khẳng định, 0 khẳng định không có trong dữ liệu (tỷ lệ có căn cứ 100,0%), 21,6 s.

Câu hỏi có điều kiện (freelance, bán thời gian, trang việc làm khác) trên cùng 40 CV: 240 câu trả lời, 2.100 khẳng định, 0 khẳng định không có trong dữ liệu; 117/120 danh sách có việc; 177/177 việc từ trang ngoài được nêu đúng nguồn; 120/120 câu hỏi tiếp dùng đúng danh sách vừa hiện.

## 12. Kiểm tra câu chữ phân biệt trong tin tuyển dụng (mở rộng)

Nguồn: `reports/jd_check.json`

35.440 tin VietJobs; 6.674 tin (18,8%) có ít nhất một cảnh báo.

| Loại | Mức | Số tin | Tỷ lệ |
|---|---|---|---|
| Giới tính | cao | 1.786 | 5,04% |
| Độ tuổi | cao | 4.213 | 11,89% |
| Hôn nhân, thai sản | cao | 58 | 0,16% |
| Dân tộc, tôn giáo | cao | 0 | 0,00% |
| Ngoại hình | trung bình | 2.012 | 5,68% |
| Hộ khẩu, quê quán | trung bình | 68 | 0,19% |

Độ chính xác cảnh báo (150 mẫu, nhãn N6): 143/150 = 95,3%, KTC 95% Wilson [90,7%; 97,7%].

| Loại | Số mẫu | Đúng | Độ chính xác |
|---|---|---|---|
| Độ tuổi | 30 | 30 | 100,0% |
| Ngoại hình | 30 | 28 | 93,3% |
| Hôn nhân, thai sản | 30 | 30 | 100,0% |
| Giới tính | 30 | 29 | 96,7% |
| Hộ khẩu, quê quán | 30 | 26 | 86,7% |

## 13. Thời gian phân tích CV (tiêu chí 5)

Nguồn: `reports/latency.json`

Máy: Intel64 Family 6 Model 154 Stepping 3, GenuineIntel, Python 3.12.6, không dùng GPU; 30 CV mỗi định dạng; khởi động mô hình 17,0 s (một lần). Đơn vị: ms, trung bình / p95. Chưa gồm gọi LLM.

| Bước | PDF | DOCX | Ảnh scan (OCR) |
|---|---|---|---|
| Đọc file | 67,9 / 97,4 | 28,5 / 34,3 | 1546,0 / 2415,3 |
| Ẩn danh | 1,5 / 2,6 | 1,4 / 2,3 | 1,1 / 1,7 |
| Trích xuất | 18,9 / 21,2 | 3,4 / 4,8 | 3,0 / 4,2 |
| Mã hóa vector | 117,3 / 164,5 | 116,7 / 164,3 | 100,5 / 143,6 |
| Nhóm ngành | 2,5 / 2,7 | 2,4 / 2,6 | 2,4 / 2,6 |
| Tổng | 208,2 / 352,1 | 152,4 / 241,0 | 1652,9 / 2530,5 |

## 14. Kiểm thử tải (tiêu chí 5)

Nguồn: `reports/load/locust_stats.csv`

Locust: 50 người dùng đồng thời, 2 phút, 36.307 tin đang mở trong CSDL (35.439 tin VietJobs, 862 tin từ trang việc làm ngoài). Thời gian phản hồi tính bằng ms.

| Loại | Yêu cầu | Số lần | Lỗi | Trung vị | p95 | p99 | Yêu cầu/s |
|---|---|---|---|---|---|---|---|
| GET | /api/admin/categories | 169 | 0 | 5 | 33 | 190 | 1,4 |
| POST | /api/applications (ứng tuyển) | 42 | 0 | 56 | 89 | 470 | 0,4 |
| GET | /api/applications/job/{id} | 60 | 0 | 11 | 36 | 107 | 0,5 |
| GET | /api/applications/mine | 67 | 0 | 9 | 26 | 160 | 0,6 |
| GET | /api/applications/recruiter/report | 24 | 0 | 11 | 19 | 22 | 0,2 |
| GET | /api/applications/recruiter/summary | 63 | 0 | 10 | 26 | 167 | 0,5 |
| PATCH | /api/applications/{id} (xem xét) | 16 | 0 | 53 | 68 | 68 | 0,1 |
| GET | /api/applications/{id}/detail | 44 | 0 | 10 | 26 | 52 | 0,4 |
| POST | /api/applications/{id}/interviews (hẹn phỏng vấn) | 10 | 0 | 60 | 76 | 76 | 0,1 |
| GET | /api/applications/{id}/timeline | 44 | 0 | 8 | 18 | 30 | 0,4 |
| POST | /api/chat/{cv_id} (chế độ cơ bản) | 57 | 0 | 120 | 380 | 750 | 0,5 |
| POST | /api/cvs (tải lên) | 14 | 0 | 24 | 157 | 157 | 0,1 |
| GET | /api/cvs/{id} (chờ phân tích) | 32 | 0 | 31 | 440 | 626 | 0,3 |
| GET | /api/interviews/calendar | 24 | 0 | 9 | 18 | 275 | 0,2 |
| POST | /api/jobs (đăng tin) | 7 | 0 | 16 | 220 | 220 | 0,1 |
| POST | /api/jobs/check | 33 | 0 | 360 | 650 | 660 | 0,3 |
| GET | /api/jobs/market | 146 | 0 | 6 | 54 | 1100 | 1,2 |
| GET | /api/jobs/mine | 63 | 0 | 8 | 29 | 566 | 0,5 |
| GET | /api/jobs/overview | 169 | 0 | 5 | 330 | 1800 | 1,4 |
| GET | /api/jobs/{id} | 490 | 0 | 7 | 28 | 480 | 4,1 |
| GET | /api/jobs/{id}/similar | 490 | 0 | 220 | 350 | 560 | 4,1 |
| GET | /api/jobs?q | 789 | 0 | 65 | 140 | 490 | 6,6 |
| GET | /api/match/external/{cv_id} (xem trước từ khóa) | 32 | 0 | 8 | 120 | 555 | 0,3 |
| GET | /api/match/jobs | 140 | 0 | 130 | 200 | 570 | 1,2 |
| GET | /api/match/jobs (lọc hình thức, nguồn) | 69 | 0 | 28 | 78 | 337 | 0,6 |
| GET | /api/match/skill-gains | 33 | 0 | 180 | 550 | 687 | 0,3 |
| GET | /api/notifications | 67 | 0 | 7 | 38 | 69 | 0,6 |
| POST | login | 21 | 0 | 300 | 580 | 616 | 0,2 |
| CV | phân tích (tải lên -> xong) | 14 | 0 | 1300 | 2559 | 2559 | 0,1 |
| POST | register | 21 | 0 | 310 | 870 | 880 | 0,2 |
|  | Aggregated | 3.250 | 0 | 28 | 320 | 660 | 27,2 |

## 15. Kiểm thử chức năng 3 phân hệ (tiêu chí 1)

Nguồn: `reports/functional.json`

Chạy lúc 2026-12-31T06:00:21: 53/53 đạt, 0 trượt, 0 bỏ qua (chi tiết từng kịch bản: `reports/functional.md`).

| Nhóm | Số kịch bản | Đạt |
|---|---|---|
| Luồng chính | 2 | 2 |
| Xác thực | 3 | 3 |
| Ứng viên | 14 | 14 |
| Phân quyền | 1 | 1 |
| Nhà tuyển dụng | 16 | 16 |
| Quản trị | 5 | 5 |
| Thông báo | 1 | 1 |
| Hồ sơ cá nhân | 1 | 1 |
| Bảo mật | 2 | 2 |
| Trang chung | 2 | 2 |
| Tự động hóa | 1 | 1 |
| Giao diện (e2e) | 5 | 5 |

## 16. Đối chiếu nhãn người (N4) với nhãn tự động (N3) (kiểm tra nhãn)

Nguồn: `reports/human_review.json`

Người chấm 100/100 cặp CV–JD (N4), so với nhãn N3 của cùng cặp. Nhãn người dồn về mức 2–3 nên không dùng làm thước đo xếp hạng; nêu như hạn chế.

| Tập | n | Khớp đúng | Lệch ≤ 1 | Kappa bậc hai | Spearman |
|---|---|---|---|---|---|
| Tất cả | 100 | 17,0% | 45,0% | -0,032 | -0,162 |
| CV thật | 60 | 11,7% | 40,0% | -0,018 | -0,145 |
| Mẫu CV tổng hợp | 40 | 25,0% | 52,5% | -0,041 | -0,134 |

## 17. Khả năng tái lập số liệu (kiểm tra số liệu)

Nguồn: `reports/reproducibility.json`

Chạy lại toàn bộ thực nghiệm tất định trên mã hiện tại (`check_repro.py --run`) và so từng giá trị với báo cáo đã lưu: 3.225 giá trị, 0 giá trị lệch quá 0,0005. Không gồm phép đo thời gian.

| Báo cáo | Số giá trị so | Số giá trị lệch | Lệch lớn nhất |
|---|---|---|---|
| `fairness.json` | 76 | 0 | 0,0000 |
| `scoring.json` | 89 | 0 | 0,0000 |
| `human_review.json` | 73 | 0 | 0,0000 |
| `jd_check.json` | 192 | 0 | 0,0000 |
| `industry_tuning.json` | 123 | 0 | 0,0000 |
| `industry.json` | 82 | 0 | 0,0000 |
| `matching.json` | 500 | 0 | 0,0000 |
| `anonymize.json` | 264 | 0 | 0,0000 |
| `parser.json` | 142 | 0 | 0,0000 |
| `tokenizer.json` | 115 | 0 | 0,0000 |
| `sources.json` | 1.569 | 0 | 0,0000 |
