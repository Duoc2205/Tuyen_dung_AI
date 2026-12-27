# Tài liệu tham khảo — bộ dữ liệu

Thông tin lấy từ metadata Kaggle (API `datasets/view`) lúc tải về ngày 13/12/2026. Mỗi bộ chỉ có một phiên bản (version 1).

## Định dạng APA 7

1. Bhawal, S. (2021). *Resume Dataset: A collection of resumes in PDF as well as string format for data extraction* (Version 1) [Data set]. Kaggle. https://www.kaggle.com/datasets/snehaanbhawal/resume-dataset
2. Arghya, S. R. (2024). *Resume Dataset: A versatile dataset for resume parsing, candidate profiling, and job matching* (Version 1) [Data set]. Kaggle. https://www.kaggle.com/datasets/saugataroyarghya/resume-dataset
3. DataTurks. (2018). *Resume Entities for NER: A document annotation dataset to perform NER on resumes* (Version 1) [Data set]. Kaggle. https://www.kaggle.com/datasets/dataturks/resume-entities-for-ner

## Phương pháp gán nhãn bằng mô hình ngôn ngữ lớn (APA 7) — dẫn ở `docs/data.md` mục 6

4. Gilardi, F., Alizadeh, M., & Kubli, M. (2023). ChatGPT outperforms crowd workers for text-annotation tasks. *Proceedings of the National Academy of Sciences, 120*(30), e2305016120. https://doi.org/10.1073/pnas.2305016120
5. Thomas, P., Spielman, S., Craswell, N., & Mitra, B. (2024). Large language models can accurately predict searcher preferences. In *Proceedings of the 47th International ACM SIGIR Conference on Research and Development in Information Retrieval* (pp. 1930–1940). ACM. https://doi.org/10.1145/3626772.3657707

## Định dạng IEEE

[1] S. Bhawal, "Resume Dataset," Kaggle, 2021. [Online]. Available: https://www.kaggle.com/datasets/snehaanbhawal/resume-dataset. [Accessed: Dec. 13, 2026].
[2] S. R. Arghya, "Resume Dataset: A Versatile Dataset for Resume Parsing, Candidate Profiling, and Job Matching," Kaggle, 2024. [Online]. Available: https://www.kaggle.com/datasets/saugataroyarghya/resume-dataset. [Accessed: Dec. 13, 2026].
[3] DataTurks, "Resume Entities for NER," Kaggle, 2018. [Online]. Available: https://www.kaggle.com/datasets/dataturks/resume-entities-for-ner. [Accessed: Dec. 13, 2026].

## Bảng thông tin

| | LiveCareer (Bhawal) | Bitfest (Arghya) | DataTurks |
|---|---|---|---|
| Tác giả / chủ sở hữu | Snehaan Bhawal | Saugata Roy Arghya | DataTurks |
| Cập nhật lần cuối | 08/08/2021 | 27/12/2024 | 12/07/2018 |
| Giấy phép | CC0: Public Domain | CC BY-NC 4.0 (phi thương mại, phải ghi nguồn) | Không ghi (Unknown) |
| Nguồn gốc nội dung | CV thu thập từ livecareer.com | CV + JD + điểm khớp (cuộc thi Bitfest) | CV tiếng Anh (Ấn Độ) gán nhãn thực thể |
| Dùng trong đồ án | Phân loại ngành (2.476 CV) | Matching tiếng Anh (344 CV, 28 JD, 9.544 cặp) | Chỉ đánh giá parser/NER nội bộ (216 CV) |

Lưu ý khi viết:
- Bitfest là CC BY-NC: được dùng cho đồ án (phi thương mại) nhưng phải trích dẫn.
- DataTurks không có giấy phép rõ ràng: nên ghi trong báo cáo là "chỉ dùng để đánh giá, không phân phối lại".
- LiveCareer: CC0 cho bộ dữ liệu, nhưng nội dung CV gốc thuộc livecareer.com, nên ghi chú điều này.
- Không có DOI. Kaggle không yêu cầu định dạng trích dẫn riêng cho các bộ này.
