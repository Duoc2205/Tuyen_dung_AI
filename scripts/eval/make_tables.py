"""Sinh bảng số liệu chương 4 từ reports/*.json -> reports/tables.md.

Không tính lại gì: chỉ đọc kết quả các script đánh giá đã lưu, định dạng số kiểu Việt Nam
(dấu phẩy thập phân) để dán vào báo cáo. Chạy lại sau mỗi lần cập nhật một script đánh giá,
nhờ vậy số trong báo cáo luôn khớp với reports/ (quy ước: không ghi số bằng tay).

    .venv/Scripts/python.exe -X utf8 scripts/eval/make_tables.py
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

R = Path("reports")
OUT = R / "tables.md"


def load(name: str):
    p = R / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def num(x, d: int = 3) -> str:
    """0.8679 -> '0,868'; None -> '–'."""
    if x is None:
        return "–"
    return f"{x + 0.0 if round(x, d) else 0.0:.{d}f}".replace(".", ",")  # tránh "-0,000"


def n0(x) -> str:
    """2106 -> '2.106' (dấu chấm phân cách hàng nghìn)."""
    return f"{int(x):,}".replace(",", ".")


def pct(x, d: int = 1) -> str:
    return "–" if x is None else num(100 * x, d) + "%"


def ci(c, f=num) -> str:
    return "–" if not c else f"[{f(c[0])}; {f(c[1])}]"


def pval(p) -> str:
    if p is None:
        return "–"
    return "< 0,001" if p < 0.001 else num(p, 3)


def table(head: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


MODELS = {"keyword": "Lọc từ khóa (cơ sở)", "tfidf": "TF-IDF", "bm25": "BM25",
          "st": "Sentence Transformers (e5-small)", "hybrid": "Kết hợp BM25 + ST",
          "proposed": "Đề xuất: xếp hạng học trên đặc trưng"}
PII = {"name": "Họ tên", "phone": "Số điện thoại", "email": "Email", "dob": "Ngày sinh", "link": "Đường dẫn (URL)",
       "house": "Số nhà, đường", "mssv": "Mã số sinh viên", "cccd": "CCCD/CMND"}
SEV = {"high": "cao", "medium": "trung bình"}
DATASETS = {"synthetic_vi/test": "CV tổng hợp tiếng Việt (test, 351 CV × 6 JD; nhãn N1)",
            "synthetic_vi/manual": "Mẫu 300 cặp CV tổng hợp (nhãn N3)",
            "real_vi": "CV thật tiếng Việt (14 CV × 15 JD; nhãn N3)",
            "bitfest/test": "Bitfest tiếng Anh (test, 28 JD; nhãn N2)"}
# Bộ nhãn N1–N9 — mô tả đầy đủ, cơ sở phương pháp và hạn chế ở docs/data.md mục 6
LABEL_SETS = [
    ("N1", "Mức phù hợp CV–JD theo cách sinh CV tổng hợp", "Quy tắc sinh dữ liệu"),
    ("N2", "Điểm khớp CV–JD của Bitfest", "Điểm gốc của bộ dữ liệu"),
    ("N3", "Mức phù hợp CV–JD thang 0–3 (210 cặp CV thật, 300 cặp CV tổng hợp)",
     "Mô hình ngôn ngữ lớn, thang chấm cố định"),
    ("N4", "Mức phù hợp CV–JD do người chấm (100 cặp lấy mẫu từ N3)", "Người chấm độc lập, không thấy N3"),
    ("N5", "Thông tin cấu trúc của 14 CV thật", "Mô hình ngôn ngữ lớn (bản nháp)"),
    ("N6", "Đúng/sai của 150 cảnh báo câu chữ phân biệt", "Mô hình ngôn ngữ lớn, tiêu chí cố định (BLLĐ 2019)"),
    ("N7", "200 câu hỏi kiểm thử chatbot kèm ý định", "Sinh bằng mô hình ngôn ngữ lớn"),
    ("N8", "Nhóm ngành của tin từ trang việc làm ngoài", "Danh mục gốc của nguồn, ánh xạ sang 16 nhóm theo bảng cố định"),
    ("N9", "204 câu hỏi huấn luyện chatbot kèm ý định", "Sinh bằng mô hình ngôn ngữ lớn, bỏ câu trùng phần test của N7"),
]


def sec_labels() -> str:
    return ("Các bảng dưới dẫn chiếu nguồn nhãn theo ký hiệu N1–N9; mô tả đầy đủ, cơ sở phương pháp và hạn chế ở "
            "`docs/data.md` mục 6.\n\n" + table(["Ký hiệu", "Bộ nhãn", "Cách gán"], [list(r) for r in LABEL_SETS]))


def sec_parser(p) -> str:
    names = {"synthetic/text_test": "CV tổng hợp – văn bản (test)", "synthetic/pdf/test": "CV tổng hợp – PDF (test)",
             "synthetic/docx/test": "CV tổng hợp – DOCX (test)", "real_vi": "CV thật tiếng Việt (nhãn N5)"}
    rows = []
    for k, lab in names.items():
        v = p.get(k)
        if not v:
            continue
        b = v["baseline"]
        rows.append([lab, v["n"], num(b["tech_skills"]["f1"]), num(v["tech_skills"]["precision"]),
                     num(v["tech_skills"]["recall"]), num(v["tech_skills"]["f1"]), num(b["soft_skills"]["f1"]),
                     num(v["soft_skills"]["f1"]), num(v["languages"]["f1"]), pct(v["edu_acc"]), pct(v["exp_within_6m"])])
    return table(["Tập", "n", "KN chuyên môn F1 (cơ sở)", "P", "R", "F1 (cải tiến)", "KN mềm F1 (cơ sở)",
                  "KN mềm F1 (cải tiến)", "Ngoại ngữ F1", "Học vấn đúng", "Kinh nghiệm lệch ≤ 6 tháng"], rows)


def sec_extraction(e) -> str:
    if not e:
        return ("_Chưa có `reports/extraction.json`: phần trích xuất bằng LLM (Claude API) đã có mã và kiểm thử với "
                "LLM giả, nhưng chưa chạy thật vì chưa dùng khóa API trả phí. Hệ thống tự quay về trích xuất theo quy tắc._")
    return "```json\n" + json.dumps(e, ensure_ascii=False, indent=1)[:3000] + "\n```"


def sec_anonymize(a, base) -> str:
    sets = {"stress_test/exact": "Bộ stress – test, biết họ tên tài khoản", "stress_test/none": "Bộ stress – test, không biết họ tên",
            "stress_test/ascii": "Bộ stress – test, họ tên không dấu", "template/exact": "CV theo mẫu (600 CV)",
            "chat/exact": "Câu hỏi chatbot (300 câu)"}
    rows = []
    for k, lab in sets.items():
        v = a["sets"].get(k)
        if not v:
            continue
        b = (base or {}).get("sets", {}).get(k, {})
        rows.append([lab, v["n_docs"], n0(v["n_pii"]), pct(b.get("pii_recall")), pct(v["pii_recall"]),
                     pct(b.get("docs_fully_clean")), pct(v["docs_fully_clean"]),
                     pct(b.get("docs_with_false_name_mask")), pct(v.get("docs_with_false_name_mask"))])
    t = table(["Tập", "Số văn bản", "Số mục PII", "Tỷ lệ che (trước)", "Tỷ lệ che (sau)", "Sạch hoàn toàn (trước)",
               "Sạch hoàn toàn (sau)", "Che nhầm (trước)", "Che nhầm (sau)"], rows)
    by = a["sets"]["stress_test/none"]["by_type"]
    t2 = table(["Loại thông tin", "Số mục", "Lọt", "Tỷ lệ che"],
               [[PII.get(k, k), v["n"], v["leaked"], pct(v["recall"])] for k, v in by.items()])
    return (t + "\n\nTheo loại (bộ stress test, không biết họ tên):\n\n" + t2 +
            f"\n\nThời gian ẩn danh: {num(a.get('anonymize_ms_per_cv'), 1)} ms/CV.")


def sec_fairness(f) -> str:
    attrs = {"gender": "Giới tính", "age": "Tuổi", "hometown": "Quê quán", "marital": "Hôn nhân"}
    rows = []
    for k, lab in attrs.items():
        for mode, ml in (("raw", "Không ẩn danh"), ("anon", "Có ẩn danh")):
            v = f["results"].get(f"{mode}/{k}")
            if v:
                rows.append([lab, ml, num(v["mean_signed_delta_pp"], 2), num(v["max_abs_delta_pp"], 2),
                             pval(v["wilcoxon_p"]), pct(v["top1_change_rate"]), pct(v["parse_diff_rate"])])
    return (f"{f['n_cvs']} CV test × 6 JD = {n0(f['n_pairs'])} cặp; Δ = điểm bản B − bản A (điểm phần trăm).\n\n" +
            table(["Thuộc tính đổi", "Chế độ", "Δ trung bình", "Δ tuyệt đối lớn nhất", "Wilcoxon p", "Đổi việc top-1",
                   "Trích xuất khác"], rows))


def sec_matching(m) -> str:
    out = []
    for ds, lab in DATASETS.items():
        rs = [r for r in m["results"] if r["dataset"] == ds]
        if not rs:
            continue
        if "ndcg@3" in rs[0]:
            rows = [[MODELS.get(r["model"], r["model"]), num(r["ndcg@1"]), num(r["ndcg@3"]), num(r["ndcg@5"]),
                     num(r["p@1"]), num(r["p@3"]), num(r["mrr"]), num(r["spearman"])] for r in rs]
            out.append(f"**{lab}**\n\n" + table(["Phương pháp", "nDCG@1", "nDCG@3", "nDCG@5", "P@1", "P@3",
                                                 "MRR", "Spearman"], rows))
        else:
            rows = [[MODELS.get(r["model"], r["model"]), num(r.get("spearman_global"))] for r in rs]
            out.append(f"**{lab}**\n\n" + table(["Phương pháp", "Spearman toàn cục"], rows))
    return "\n\n".join(out)


def sec_significance(m) -> str:
    out = []
    for ds, s in m["significance"].items():
        rows = []
        for k, v in s["vs"].items():
            a, b = k.split("_vs_")
            if a == "keyword":
                continue
            rows.append([f"{MODELS.get(a, a)} − {MODELS.get(b, b)}", num(v["mean_diff"]), ci(v["ci95"]),
                         pval(v["wilcoxon_p"]), pval(v["p_holm"])])
        out.append(f"**{DATASETS.get(ds, ds)}** ({s['metric']}, {s['n_queries']} truy vấn)\n\n" +
                   table(["So sánh", "Chênh lệch TB", "KTC 95% (bootstrap)", "Wilcoxon p", "p (Holm)"], rows))
    return "\n\n".join(out)


def sec_tokenizer(t) -> str:
    by: dict[str, dict] = {}
    for r in t["results"]:
        d = by.setdefault(r["tokenizer"], {})
        if "dataset" not in r:
            d["meta"] = r
        else:
            d[(r["dataset"], r["method"])] = r.get("ndcg@3", r.get("spearman_global"))
    names = {"syllable_unigram": "Âm tiết", "syllable_bigram": "Âm tiết + bigram (dùng trong hệ thống)",
             "underthesea": "Tách từ underthesea"}
    rows = [[names.get(k, k)] + [num(d.get((ds, m))) for ds in ("synthetic_vi/test", "real_vi", "synthetic_vi/manual")
                                 for m in ("bm25", "hybrid")]
            + [n0(d["meta"]["vocab_jd"]), num(d["meta"]["ms_per_text"], 2)] for k, d in by.items()]
    return (f"{n0(t['n_jd'])} JD. Tổng hợp và thật: nDCG@3; mẫu 300 cặp (N3): Spearman toàn cục.\n\n" +
            table(["Tách từ", "Tổng hợp BM25", "Tổng hợp kết hợp", "Thật BM25", "Thật kết hợp", "Gán tay BM25",
                   "Gán tay kết hợp", "Từ vựng JD", "ms/văn bản"], rows))


def sec_scoring(s) -> str:
    w = lambda x: ", ".join(f"{k} {num(v, 2)}" for k, v in x["weights"].items())
    head = (f"Trọng số mặc định: {w(s['default'])}. Trọng số hiệu chỉnh trên val: {w(s['tuned'])} "
            f"(nDCG@3 val = {num(s['tuned'].get('val_ndcg@3'))}).\n\n")
    names = {"keyword": "Lọc từ khóa", "system_default": "Hệ thống – trọng số mặc định",
             "system_tuned": "Hệ thống – trọng số hiệu chỉnh"}
    out = []
    for ds, v in s["results"].items():
        k0 = next(iter(v.values()))
        if "ndcg@3" in k0:
            rows = [[names.get(k, k), num(r["ndcg@1"]), num(r["ndcg@3"]), num(r["p@1"]), num(r["mrr"]),
                     num(r["spearman"])] for k, r in v.items()]
            out.append(f"**{DATASETS.get(ds, ds)}**\n\n" + table(["Bộ chấm", "nDCG@1", "nDCG@3", "P@1", "MRR",
                                                                  "Spearman"], rows))
        else:
            rows = [[names.get(k, k), num(r.get("spearman_global"))] for k, r in v.items()]
            out.append(f"**{DATASETS.get(ds, ds)}**\n\n" + table(["Bộ chấm", "Spearman toàn cục"], rows))
    return head + "\n\n".join(out)


def sec_industry(i) -> str:
    names = {"synthetic_vi": "CV tổng hợp tiếng Việt (test)", "livecareer": "LiveCareer tiếng Anh",
             "real_vi": "CV thật tiếng Việt"}
    meth = {"knn_baseline": "kNN gốc", "knn_tuned": "kNN + hiệu chỉnh cỡ nhóm",
            "knn_system": "kNN + hiệu chỉnh + dời tâm CV tiếng Anh (dùng trong hệ thống)",
            "knn_linear": "kNN + hiệu chỉnh + ánh xạ học từ nhãn (đối chiếu)",
            "knn_hybrid": "kNN + hiệu chỉnh + từ khóa", "svm_tfidf": "TF-IDF + SVM (phân loại có giám sát, tham chiếu)"}
    rows, tests, shifts = [], [], []
    for ds, lab in names.items():
        v = i.get(ds)
        if not v:
            continue
        for k, ml in meth.items():
            r = v.get(k)
            if r:
                rows.append([lab, ml, r["n"], pct(r["top1"]), ci(r.get("top1_ci95"), pct), pct(r["top3"])])
        t = v.get("tuned_vs_baseline_top1")
        if t:
            tests.append([lab, num(t["diff"]), ci(t["ci95"]), t["mcnemar"]["b_only_correct"],
                          t["mcnemar"]["a_only_correct"], pval(t["mcnemar"]["p_exact"])])
        if v.get("n_english"):  # CV tiếng Việt không bị dời nên hai cấu hình như nhau
            shifts += [[lab, f"Top-{m}", num(s["diff"]), ci(s["ci95"]), s["mcnemar"]["b_only_correct"], s["mcnemar"]["a_only_correct"],
                        pval(s["mcnemar"]["p_exact"])] for m in (1, 3) for s in [v[f"system_vs_tuned_top{m}"]]]
    en = load("industry_en")
    meth_en = {"shift": "Dời tâm, a =", "linear": "Ánh xạ tuyến tính có nhãn, λ ="}
    tr = en and en["livecareer_train"]
    en_txt = ("\n\nTác dụng của dời tâm trên CV tiếng Anh (cấu hình hệ thống so với kNN + hiệu chỉnh):\n\n" +
              table(["Tập", "Chỉ số", "Chênh lệch", "KTC 95%", "Chỉ bản dời tâm đúng", "Chỉ bản không dời đúng", "McNemar p"], shifts) +
              f"\n\nTrên {n0(en['n']['train'])} CV LiveCareer train (nhãn không dùng khi chọn): Top-1 {pct(tr['before']['top1'])} -> "
              f"{pct(tr['after']['top1'])}, Top-3 {pct(tr['before']['top3'])} -> {pct(tr['after']['top3'])}.\n\n"
              f"Chọn cách nối CV tiếng Anh với JD tiếng Việt trên val (`reports/industry_en.json`, Top-1 / Top-3). Ngành chưa gặp: mỗi ngành "
              f"gốc chấm bằng ánh xạ không học ngành đó. Nguồn độc lập: {n0(en['n']['jobs'])} tin trang ngoài có nhãn N8. Chọn theo trung bình "
              f"Top-1 của ba phép đo; quy tắc viết ban đầu (Top-1 val cao nhất, không kém a = 0 ở hai phép đo còn lại) chọn λ = "
              f"{en['first_rule']['param']}, đã đổi trước khi chấm test vì nó kém hẳn ở ngành chưa gặp.\n\n" +
              table(["Cách nối", f"LiveCareer val ({en['n']['val']} CV)", "Ngành chưa gặp", "Nguồn độc lập", "TB Top-1", "Chọn"],
                    [[f"{meth_en[r['method']]} {num(r['param'], 2).rstrip('0').rstrip(',')}"] +
                     [f"{pct(r[s]['top1'])} / {pct(r[s]['top3'])}" for s in ("val", "loo", "jobs")] +
                     [pct(r["mean_top1"]), "✔" if {k: r[k] for k in ("method", "param")} == en["best"] else ""]
                     for r in en["rows"]])) if en else ""
    return (table(["Tập", "Phương pháp", "n", "Top-1", "KTC 95% Top-1", "Top-3"], rows) +
            "\n\nkNN hiệu chỉnh so với kNN gốc (Top-1):\n\n" +
            table(["Tập", "Chênh lệch", "KTC 95%", "Chỉ bản hiệu chỉnh đúng", "Chỉ bản gốc đúng", "McNemar p"], tests) + en_txt)


def sec_chatbot(c) -> str:
    rows = []
    for k, lab in (("rules", "Luật từ khóa"), ("model", "Mô hình (embedding + hồi quy logistic)"), ("system", "Hệ thống: mô hình khi đủ chắc, không thì luật")):
        v = c[f"intent_test_{k}"]
        rows.append([lab, v["n"], pct(v["accuracy"]), ci(v["accuracy_ci95"], pct), num(v["macro_f1"]),
                     f"{pct(v['job_ref_accuracy'])} ({v['job_ref_n']})"])
    cv, d = c["intent_cv"], c["system_vs_rules"]
    cv_rows = [["Luật từ khóa", "–", "–", pct(cv["rules"]["accuracy"]), num(cv["rules"]["macro_f1"])]] + [
        [lab, r["C"], num(r["min_prob"], 1) if r["min_prob"] else "–", pct(r["accuracy"]), num(r["macro_f1"])]
        for lab, r in (("Luật, không khớp mẫu nào thì mô hình", cv["best"]["rules_then_model"]), ("Mô hình", cv["best"]["model"]),
                       ("Mô hình khi đủ chắc, không thì luật (chọn)", cv["best"]["model_then_rules"]))]
    g = c["grounding"]
    f = g["filtered"]
    return (f"Chế độ cơ bản (không gọi LLM). Chọn cách nhận dạng ý định bằng kiểm tra chéo 5 phần × 5 lần trên {cv['n']} câu N9 "
            "(luật được chỉnh trên phần dev của N7 nên không so trên dev); mỗi cách lấy tham số tốt nhất:\n\n" +
            table(["Cách nhận dạng", "C", "Ngưỡng xác suất", "Độ chính xác", "Macro-F1"], cv_rows) +
            "\n\nKết quả trên phần test của N7:\n\n" +
            table(["Cách nhận dạng", "Số câu", "Độ chính xác ý định", "KTC 95%", "Macro-F1", "Nhận đúng việc được nhắc"], rows) +
            f"\n\nHệ thống so với luật từ khóa: chênh lệch {num(100 * d['mean_diff'], 1)} điểm phần trăm, KTC 95% "
            f"[{num(100 * d['ci95'][0], 1)}; {num(100 * d['ci95'][1], 1)}], Wilcoxon p = {num(d['wilcoxon_p'])}."
            f"\n\nĐộ trung thực: {n0(g['answers'])} câu trả lời trên {g['n_cv']} CV, {n0(g['claims'])} khẳng định, "
            f"{g['unsupported']} khẳng định không có trong dữ liệu (tỷ lệ có căn cứ {pct(g['claim_support_rate'])}), "
            f"{num(g['seconds'], 1)} s."
            f"\n\nCâu hỏi có điều kiện (freelance, bán thời gian, trang việc làm khác) trên cùng {g['n_cv']} CV: {n0(f['answers'])} câu trả lời, "
            f"{n0(f['claims'])} khẳng định, {f['unsupported']} khẳng định không có trong dữ liệu; {f['lists_with_jobs']}/{f['lists']} danh sách có việc; "
            f"{f['external_named']}/{f['external_jobs']} việc từ trang ngoài được nêu đúng nguồn; "
            f"{f['followup_same_list']}/{f['lists']} câu hỏi tiếp dùng đúng danh sách vừa hiện.")


def sec_jd_check(j) -> str:
    rows = [[v["label"], SEV.get(v["severity"], v["severity"]), n0(v["jobs"]), pct(v["rate"], 2)]
            for v in j["by_rule"].values()]
    t = (f"{n0(j['jobs'])} tin VietJobs; {n0(j['flagged_any'])} tin ({pct(j['flagged_any_rate'])}) có ít nhất một cảnh báo.\n\n" +
         table(["Loại", "Mức", "Số tin", "Tỷ lệ"], rows))
    r = j.get("label_review")
    if r:
        rr = [[j["by_rule"].get(k, {}).get("label", k), v["n"], v["correct"], pct(v["precision"])]
              for k, v in r["by_rule"].items()]
        t += (f"\n\nĐộ chính xác cảnh báo ({r['n']} mẫu, nhãn N6): "
              f"{r['correct']}/{r['n']} = {pct(r['precision'])}, KTC 95% Wilson {ci(r['ci95'], pct)}.\n\n" +
              table(["Loại", "Số mẫu", "Đúng", "Độ chính xác"], rr))
    return t


def sec_latency(l) -> str:
    steps = ["read", "anonymize", "parse", "embed", "industry", "total"]
    names = {"read": "Đọc file", "anonymize": "Ẩn danh", "parse": "Trích xuất", "embed": "Mã hóa vector",
             "industry": "Nhóm ngành", "total": "Tổng"}
    fm = {"pdf": "PDF", "docx": "DOCX", "png_ocr": "Ảnh scan (OCR)"}
    rows = []
    for s in steps:
        rows.append([names[s]] + [f"{num(l['formats'][f][s]['mean_ms'], 1)} / {num(l['formats'][f][s]['p95_ms'], 1)}"
                                  if s in l["formats"].get(f, {}) else "–" for f in fm])
    mc = l["machine"]
    return (f"Máy: {mc['cpu']}, Python {mc['python']}, {'có' if mc['gpu'] else 'không dùng'} GPU; "
            f"{l['n_per_format']} CV mỗi định dạng; khởi động mô hình {num(l['warmup_s'], 1)} s (một lần). "
            "Đơn vị: ms, trung bình / p95. Chưa gồm gọi LLM.\n\n" + table(["Bước"] + list(fm.values()), rows))


def sec_load() -> str:
    p = R / "load" / "locust_stats.csv"
    if not p.exists():
        return "_Chưa có reports/load/locust_stats.csv._"
    rows = list(csv.DictReader(p.open(encoding="utf-8")))
    f = lambda x: num(float(x), 0)
    body = [[r["Type"] or "", r["Name"], n0(r["Request Count"]), r["Failure Count"], f(r["50%"]), f(r["95%"]),
             f(r["99%"]), num(float(r["Requests/s"]), 1)] for r in rows]
    n = json.loads((R / "load" / "db_counts.json").read_text(encoding="utf-8"))
    return (f"Locust: 50 người dùng đồng thời, 2 phút, {n0(n['jobs_open'])} tin đang mở trong CSDL ({n0(n['vietjobs'])} tin VietJobs, "
            f"{n0(n['external'])} tin từ trang việc làm ngoài). Thời gian phản hồi tính bằng ms.\n\n" +
            table(["Loại", "Yêu cầu", "Số lần", "Lỗi", "Trung vị", "p95", "p99", "Yêu cầu/s"], body))


def sec_functional(fu) -> str:
    s = fu["summary"]
    cnt = Counter((c["module"], c["status"]) for c in fu["cases"])
    mods = list(dict.fromkeys(c["module"] for c in fu["cases"]))
    rows = [[m, sum(v for (mm, _), v in cnt.items() if mm == m), cnt.get((m, "passed"), 0)] for m in mods]
    return (f"Chạy lúc {fu['generated']}: {s['passed']}/{s['total']} đạt, {s['failed']} trượt, {s['skipped']} bỏ qua "
            "(chi tiết từng kịch bản: `reports/functional.md`).\n\n" + table(["Nhóm", "Số kịch bản", "Đạt"], rows))


def sec_human(h) -> str:
    rows = [[{"all": "Tất cả", "real_vi": "CV thật", "synthetic_vi_manual": "Mẫu CV tổng hợp"}.get(k, k), v["n"], pct(v["exact"]), pct(v["within_1"]), num(v["kappa_quadratic"]), num(v["spearman"])]
            for k, v in h["agreement"].items()]
    return (f"Người chấm {h['n_reviewed']}/{h['n_total']} cặp CV–JD (N4), so với nhãn N3 của cùng cặp. Nhãn người dồn "
            "về mức 2–3 nên không dùng làm thước đo xếp hạng; nêu như hạn chế.\n\n" +
            table(["Tập", "n", "Khớp đúng", "Lệch ≤ 1", "Kappa bậc hai", "Spearman"], rows))


SRC = {"freelancer": "Freelancer.com", "jobicy": "Jobicy", "remotive": "Remotive", "himalayas": "Himalayas"}
WT = {"full_time": "Toàn thời gian", "part_time": "Bán thời gian", "freelance": "Freelance", "internship": "Thực tập"}


def sec_sources(x) -> str:
    c, k, d2 = x["collection"], x["industry_knn_vs_n8"], x["direction2"]
    rows = [[SRC[s], v.get("calls", "–"), n0(v.get("raw_unique", 0)), n0(v["jobs"]), num(v.get("seconds"), 1),
             ", ".join(f"{WT.get(w, w)} {n0(n)}" for w, n in v["work_type"].items()), pct(v["has_pay"]),
             pct(v["has_deadline"]), pct(v["n8_mapped"]), num(v["mean_skills"], 1)] for s, v in c.items() if s in SRC]
    out = [f"Ảnh chụp lấy lúc {x['fetched_at']} (UTC); số liệu thay đổi theo ngày lấy.\n",
           table(["Nguồn", "Lần gọi", "Tin thô (khác nhau)", "Tin giữ lại", "Thời gian (s)", "Hình thức", "Có thù lao", "Có hạn nộp",
                  "Có nhãn N8", "Kỹ năng/tin"], rows),
           f"\nGán nhóm ngành bằng kNN (cấu hình của hệ thống) so với nhãn N8 trên {n0(k['n_labeled'])} tin có nhãn "
           f"({n0(k['n_unlabeled'])} tin còn lại không ánh xạ được, hệ thống dùng kNN):\n",
           table(["Tập", "n", "Top-1", "KTC 95% Top-1", "Top-3"],
                 [["Tất cả", n0(k["n_labeled"]), pct(k["top1"][0]), ci(k["top1"][1:], pct), pct(k["top3"][0])]] +
                 [[SRC[s], n0(v["n"]), pct(v["top1"]), "–", pct(v["top3"])] for s, v in k["by_source"].items()]),
           f"\nLĩnh vực con: {pct(x['subcategory']['vietjobs']['covered'])} tin VietJobs "
           f"({n0(x['subcategory']['vietjobs']['n'])} tin) và {pct(x['subcategory']['external']['covered'])} tin ngoài "
           "xếp được vào một lĩnh vực con cụ thể.\n",
           f"Hướng 2 — tìm thêm theo từ khóa tổng hợp từ CV ({', '.join(d2['queries'])}; kho tin "
           f"{n0(d2['pool_size']['general'])} → {n0(d2['pool_size']['general_queries'])}), top-{d2['k']} theo điểm phù hợp:\n"]
    names = {"all": "Tất cả", "synthetic_vi": "CV tổng hợp tiếng Việt", "livecareer": "LiveCareer tiếng Anh",
             "targeted": "CV thuộc nhóm ngành được tìm riêng", "untargeted": "CV thuộc nhóm ngành khác"}
    metr = {"p_at_k": f"P@{d2['k']} nhóm ngành", "hit_at_k": f"Hit@{d2['k']}", "best": "Điểm cao nhất"}
    rows = []
    for ds, v in d2["sets"].items():
        for m, ml in metr.items():
            r = v[m]
            rows.append([names.get(ds, ds), v["n_cv"], ml, num(r["general"][0]), num(r["general_queries"][0]),
                         num(r["paired"]["mean_diff"]), ci(r["paired"]["ci95"]), pval(r["paired"]["wilcoxon_p"])])
    out.append(table(["Tập CV", "n", "Chỉ số", "Lượt chung", "Lượt chung + từ khóa", "Chênh lệch", "KTC 95%", "Wilcoxon p"], rows))
    if "gate_text" in d2["sets"]["all"]["p_at_k"]:
        out.append("\nLọc cùng nhóm ngành (tin ngoài chỉ gợi ý khi nhóm ngành của tin thuộc top-3 nhóm ngành kNN của CV), trên kho "
                   "lượt chung + từ khóa. (a) nhóm ngành của tin do kNN gán từ nội dung tin (không dùng N8); (b) như hệ thống triển "
                   "khai: N8 nếu có, không thì kNN — dùng chung nhãn với tiêu chí chấm nên là cận trên. Chênh lệch, KTC, p: (a) so "
                   "với không lọc.\n")
        rows = []
        for ds, v in d2["sets"].items():
            for m in ("p_at_k", "hit_at_k"):
                r = v[m]
                rows.append([names.get(ds, ds), v["n_cv"], metr[m], num(r["general"][0]), num(r["general_queries"][0]),
                             num(r["gate_text"][0]), num(r["paired_gate"]["mean_diff"]), ci(r["paired_gate"]["ci95"]),
                             pval(r["paired_gate"]["wilcoxon_p"]), num(r["gate"][0]), n0(round(v["mean_pool"]["gate_text"]))])
        out.append(table(["Tập CV", "n", "Chỉ số", "Lượt chung", "+ từ khóa", "+ từ khóa, lọc (a)", "Chênh lệch", "KTC 95%",
                          "Wilcoxon p", "+ từ khóa, lọc (b)", "Tin qua lọc (a)/CV"], rows))
    cs = x.get("cv_search")
    if cs:
        k, ch = cs["k"], cs["choice"]
        pol = {"skills": "tối đa 3 kỹ năng (thiếu thì bù nhóm ngành)", "category": "nhóm ngành top-1 + 2 kỹ năng"}
        out.append(f"\nỨng viên tự bấm tìm cho một CV (ảnh chụp các lượt {', '.join(b[:16].replace('T', ' ') for b in cs['batches'])} UTC; "
                   f"mẫu {cs['sample_per_set']} CV mỗi tập ở val và test, seed 42; {cs['distinct_queries']} từ khóa khác nhau, "
                   f"{n0(sum(cs['calls'].values()))} lần gọi, {sum(cs['errors'].values())} lỗi; {n0(cs['jobs'])} tin, "
                   f"{pct(cs['n8_mapped'])} có nhãn N8). Chọn cách chọn từ khóa và có lọc cùng nhóm ngành hay không trên CV val "
                   f"(P@{k} của danh sách ứng viên thấy sau khi bấm):\n")
        rows = [[pol[p], "có" if g else "không", num(cs["val"][p]["all"]["p_at_k"]["after_gate" if g else "after"][0]),
                 num(cs["val"][p]["all"]["hit_at_k"]["after_gate" if g else "after"][0]),
                 "**chọn**" if (p, g) == (ch["policy"], ch["gate"]) else ""] for p in cs["policies"] for g in (False, True)]
        out.append(table(["Từ khóa", "Lọc nhóm ngành", f"P@{k} (val)", f"Hit@{k} (val)", ""], rows))
        lst = "after_gate" if ch["gate"] else "after"
        out.append(f"\nTrên CV test với cách đã chọn: trước khi bấm = tin ngoài có sẵn trong gợi ý (lượt chung + từ khóa tổng hợp, "
                   f"lọc (a)); kết quả tìm = danh sách hiện ra sau khi bấm; gợi ý sau khi bấm = tin tìm được vào kho chung, cùng bộ "
                   f"lọc. Thời gian một lượt mô phỏng từ thời gian từng lần gọi (các nguồn song song, nghỉ 1 giây giữa hai từ khóa), "
                   f"chưa gồm lưu + mã hóa tin mới.\n")
        rows = []
        for ds, v in cs["test"][ch["policy"]].items():
            for m, ml in (("p_at_k", f"P@{k} nhóm ngành"), ("hit_at_k", f"Hit@{k}")):
                r = v[m]
                rows.append([names.get(ds, ds), v["n_cv"], ml, num(r["before"][0]), num(r[lst][0]), num(r["paired"][lst]["mean_diff"]),
                             ci(r["paired"][lst]["ci95"]), pval(r["paired"][lst]["wilcoxon_p"]), num(r["combined"][0]),
                             pval(r["paired"]["combined"]["wilcoxon_p"])])
        out.append(table(["Tập CV", "n", "Chỉ số", "Trước khi bấm", "Kết quả tìm", "Chênh lệch", "KTC 95%", "Wilcoxon p",
                          "Gợi ý sau khi bấm", "p (gợi ý sau)"], rows))
        f = "gated_mean" if ch["gate"] else "mean"
        rows = [[names.get(ds, ds), v["n_cv"], num(v["queries_per_cv"], 2), num(v["found_per_cv"][f], 1),
                 pct(v["share_ge_k_gated" if ch["gate"] else "share_ge_k"]), num(v["latency_s"]["median"], 1), num(v["latency_s"]["p95"], 1)]
                for ds, v in cs["test"][ch["policy"]].items()]
        out.append("\n" + table(["Tập CV", "n", "Từ khóa/CV", "Tin hiện ra/CV", f"≥ {k} tin", "Thời gian trung vị (s)", "p95 (s)"], rows))
    return "\n".join(out)


def sec_repro(d) -> str:
    rows = [[f"`{k}.json`", n0(v["values"]), v["different"], num(v["max_abs_diff"], 4)] for k, v in d["reports"].items()]
    tot, bad = sum(v["values"] for v in d["reports"].values()), sum(v["different"] for v in d["reports"].values())
    return (f"Chạy lại toàn bộ thực nghiệm tất định trên mã hiện tại (`check_repro.py --run`) và so từng giá trị với báo cáo đã lưu: "
            f"{n0(tot)} giá trị, {n0(bad)} giá trị lệch quá {num(d['tolerance'], 4)}. Không gồm phép đo thời gian.\n\n" +
            table(["Báo cáo", "Số giá trị so", "Số giá trị lệch", "Lệch lớn nhất"], rows))


SECTIONS = [  # (tiêu đề, tên report, hàm, tiêu chí đề cương)
    ("Trích xuất thông tin CV theo quy tắc: phương pháp cơ sở và cải tiến", "parser", sec_parser, "tiêu chí 2"),
    ("Trích xuất bằng LLM kèm trích dẫn", "extraction", sec_extraction, "tiêu chí 2"),
    ("Ẩn danh thông tin cá nhân", "anonymize", None, "tiêu chí 5"),
    ("Kiểm định công bằng bằng CV đối chứng", "fairness", sec_fairness, "mở rộng"),
    ("So khớp CV – việc làm", "matching", sec_matching, "tiêu chí 3"),
    ("Kiểm định ý nghĩa thống kê (so khớp)", "matching", sec_significance, "tiêu chí 3"),
    ("So sánh cách tách từ cho BM25", "tokenizer", sec_tokenizer, "tiêu chí 3"),
    ("Bộ chấm điểm của hệ thống (trọng số hiệu chỉnh)", "scoring", sec_scoring, "tiêu chí 3"),
    ("Gợi ý nhóm ngành (kNN theo JD đã biết)", "industry", sec_industry, "tiêu chí 4"),
    ("Việc làm từ trang việc làm ngoài (đồng bộ theo lịch + tìm theo CV)", "sources", sec_sources, "mở rộng theo GVHD"),
    ("Chatbot chế độ cơ bản", "chatbot", sec_chatbot, "phạm vi chatbot"),
    ("Kiểm tra câu chữ phân biệt trong tin tuyển dụng", "jd_check", sec_jd_check, "mở rộng"),
    ("Thời gian phân tích CV", "latency", sec_latency, "tiêu chí 5"),
    ("Kiểm thử tải", None, None, "tiêu chí 5"),
    ("Kiểm thử chức năng 3 phân hệ", "functional", sec_functional, "tiêu chí 1"),
    ("Đối chiếu nhãn người (N4) với nhãn tự động (N3)", "human_review", sec_human, "kiểm tra nhãn"),
    ("Khả năng tái lập số liệu", "reproducibility", sec_repro, "kiểm tra số liệu"),
]


def main() -> None:
    parts = ["# Bảng số liệu chương 4 (sinh tự động)", "",
             f"Sinh bởi `scripts/eval/make_tables.py` lúc {datetime.now():%Y-%m-%d %H:%M} từ `reports/*.json`. "
             "Không sửa tay — chạy lại script sau khi cập nhật thực nghiệm. Dấu phẩy là dấu thập phân.", "",
             "## Nguồn nhãn\n", sec_labels(), ""]
    for i, (title, name, fn, crit) in enumerate(SECTIONS, 1):
        parts.append(f"## {i}. {title} ({crit})\n")
        if title.startswith("Kiểm thử tải"):
            body = sec_load()
        elif name == "anonymize":
            a = load("anonymize")
            body = sec_anonymize(a, load("anonymize_baseline")) if a else "_Thiếu reports/anonymize.json._"
        else:
            data = load(name)
            body = fn(data) if (data is not None or name == "extraction") else f"_Thiếu reports/{name}.json._"
        parts += [f"Nguồn: `reports/{name}.json`\n" if name else "Nguồn: `reports/load/locust_stats.csv`\n", body, ""]
    OUT.write_text("\n".join(parts), encoding="utf-8")
    print(f"-> {OUT} ({len(SECTIONS)} mục)")


if __name__ == "__main__":
    main()
