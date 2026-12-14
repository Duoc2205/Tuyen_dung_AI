# backend (dự kiến)

FastAPI, gọi thẳng `src/tdai`. Endpoint dự kiến:
- `POST /parse`    — nhận file CV (PDF/DOCX) -> JSON theo schema CV (docs/data_schema.md)
- `POST /classify` — CV -> ngành (16 nhóm VietJobs) + xác suất
- `POST /match`    — CV + danh sách JD (hoặc lọc từ VietJobs) -> xếp hạng kèm giải thích (kỹ năng thiếu/khớp, học vấn, kinh nghiệm)

Bắt đầu sau khi có mô hình parser/classifier/matcher tốt hơn baseline.
