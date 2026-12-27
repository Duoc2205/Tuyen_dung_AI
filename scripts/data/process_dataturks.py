"""Chuyển bộ DataTurks "Entity Recognition in Resumes" (Kaggle dataturks/resume-entities-for-ner) sang JSONL NER sạch.

Giấy phép không rõ -> CHỈ dùng đánh giá nội bộ, không phát hành lại.

Các bước:
  1. offset gốc có end *bao gồm* -> đổi sang end *loại trừ*; cắt khoảng trắng hai đầu span và chỉnh offset;
     span 'Name' bị cắt giữa từ được mở rộng tới biên từ (để không sót chữ của họ tên sau khi che);
  2. span lệch văn bản: thử căn lại (tìm đúng chuỗi trong cửa sổ +-64 ký tự quanh offset gốc, chọn vị trí gần
     nhất; offset gốc bị trôi dần +4/+8/... trong ~45 tài liệu); không tìm thấy -> bỏ (text_mismatch).
     Tắt bước căn lại bằng --no-realign;
  3. bỏ nhãn UNKNOWN / annotation không có nhãn, bỏ span trùng hệt;
  4. 'Email Address': là URL (indeed...) -> profile_url, có '@' -> email; còn lại bỏ;
     'Skills' dài > 200 ký tự -> skills_section;
  5. giải quyết chồng lấn: giữ span dài nhất (hoà: vị trí sớm hơn);
  6. đổi tên nhãn theo schema (Designation->job_title, Companies worked at->company, ...);
  7. bỏ tài liệu trùng (chính xác + gần trùng theo cosine TF-IDF ký tự >= 0.9), giữ bản có nhiều span nhất;
  8. che PII trong văn bản: họ tên -> [NAME], email -> [EMAIL], SĐT -> [PHONE], URL (kể cả indeed.com/r/...
     bị xuống dòng) -> [URL]; TÍNH LẠI offset mọi span và kiểm tra lại văn bản từng span sau khi che;
  9. chia train/val/test 80/10/10 theo tài liệu, seed 42.

Cách dùng (chạy từ gốc repo):
  .venv/Scripts/python.exe -X utf8 scripts/data/process_dataturks.py
  (tùy chọn) --input "data/raw/kaggle/dataturks__resume-entities-for-ner/Entity Recognition in Resumes.json"
             --out-dir data/processed/ner --near-dup 0.9 --no-realign

Đầu ra: data/processed/ner/dataturks.jsonl  ({doc_id, text, spans:[{start,end,label,text}], split})
        data/processed/ner/dataturks_stats.json
"""
import argparse, json, re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from tdai.anonymize import EMAIL, URL, looks_like_name

SEED = 42
LABEL_MAP = {
    "Designation": "job_title",
    "Companies worked at": "company",
    "Degree": "degree",
    "College Name": "institution",
    "Graduation Year": "edu_year",
    "Skills": "skill",
    "Location": "location",
    "Name": "person_name",
    "Years of Experience": "experience_years",
    # nhãn phát sinh trong quá trình làm sạch
    "PROFILE_URL": "profile_url",
    "EMAIL": "email",
    "SKILLS_SECTION": "skills_section",
}
SKILLS_MAX_LEN = 200
REALIGN_WINDOW = 64

# URL hồ sơ indeed, có thể bị ngắt dòng sau '-' hoặc '/' (vd 'indeed.com/r/Ten-\nHo/abc...')
INDEED_URL = re.compile(r"(?:https?://)?(?:www\.)?i?ndeed\.com/r/(?:[A-Za-z0-9%._~\-/]|(?<=[-/])[ \t]*\n[ \t]*(?=[A-Za-z0-9]))+")
# SĐT: Ấn Độ (+91 / 10 số bắt đầu 6-9, có thể cách 5-5), quốc tế có dấu +
PHONE_IN = re.compile(r"(?<![\w/])(?:\+?91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?![\w/])")
PHONE_GEN = re.compile(r"(?<![\w/])\+\d{1,3}[\s-]?\(?\d{2,5}\)?(?:[\s-]?\d{2,5}){2,3}(?![\w/])")
URLISH = re.compile(r"https?://|www\.|\.com\b|/r/", re.I)
TOKEN_PRIORITY = {"[URL]": 3, "[EMAIL]": 2, "[PHONE]": 1, "[NAME]": 0}


# ---------------------------------------------------------------- đọc & làm sạch span
def load_docs(path):
    docs = []
    with open(path, encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                docs.append(json.loads(ln))
    return docs


def trim(content, s, e):
    while s < e and content[s].isspace():
        s += 1
    while e > s and content[e - 1].isspace():
        e -= 1
    return s, e


def realign(content, s, text):
    """Tìm `text` gần offset s nhất trong cửa sổ +-REALIGN_WINDOW. Trả về start mới hoặc None."""
    lo = max(0, s - REALIGN_WINDOW)
    hi = min(len(content), s + len(text) + REALIGN_WINDOW)
    best = None
    i = content.find(text, lo, hi)
    while i != -1:
        if best is None or abs(i - s) < abs(best - s):
            best = i
        i = content.find(text, i + 1, hi)
    return best


def extract_spans(doc, drops, raw_labels, realign_on, counters):
    content = doc["content"]
    spans = []
    for ann in doc.get("annotation") or []:
        labels = ann.get("label") or []
        if isinstance(labels, str):
            labels = [labels]
        for p in ann.get("points") or []:
            raw_labels.update(labels or ["<none>"])
            if not labels:
                drops["no_label"] += 1
                continue
            s, e_incl, t = int(p["start"]), int(p["end"]), p.get("text") or ""
            e = e_incl + 1                       # end loại trừ
            t_trim = t.strip()
            if not t_trim:
                drops["empty_text"] += len(labels)
                continue
            if content[s:e] == t:
                ns, ne = trim(content, s, e)
            elif content[s:e].strip() == t_trim:
                ns, ne = trim(content, s, e)
            elif realign_on and (r := realign(content, s, t_trim)) is not None:
                ns, ne = r, r + len(t_trim)
                counters["realigned"] += len(labels)
                counters["realign_shift"][str(r - s)] += len(labels)
            else:
                drops["text_mismatch"] += len(labels)
                continue
            if content[ns:ne] != t_trim:
                drops["text_mismatch"] += len(labels)
                continue
            if "Name" in labels:
                ns0, ne0 = ns, ne
                # span họ tên bị cắt cụt giữa từ (vd thiếu chữ cái cuối) -> mở rộng tới biên từ,
                # nếu không phần tên còn sót lại sau khi che thành [NAME]
                while ns > 0 and content[ns - 1].isalpha() and content[ns].isalpha():
                    ns -= 1
                while ne < len(content) and content[ne].isalpha() and content[ne - 1].isalpha():
                    ne += 1
                if (ns, ne) != (ns0, ne0):
                    counters["name_span_extended_to_word"] += 1
                    t_trim = content[ns:ne]
            if (ns, ne) != (s, e):
                counters["trimmed_or_moved"] += len(labels)
            for lb in labels:
                spans.append({"start": ns, "end": ne, "label": lb})
    return spans


def relabel(spans, content, drops, counters):
    out, seen = [], set()
    for sp in spans:
        k = (sp["start"], sp["end"], sp["label"])
        if k in seen:
            drops["duplicate_span"] += 1
            continue
        seen.add(k)
        lb, txt = sp["label"], content[sp["start"]:sp["end"]]
        if lb == "UNKNOWN":
            drops["unknown_label"] += 1
            continue
        if lb == "Email Address":
            if URLISH.search(txt):
                lb = "PROFILE_URL"
            elif "@" in txt:
                lb = "EMAIL"
            else:
                drops["email_not_url_or_email"] += 1
                continue
        if lb == "Skills" and len(txt) > SKILLS_MAX_LEN:
            lb = "SKILLS_SECTION"
            counters["skills_to_section"] += 1
        if lb not in LABEL_MAP:
            drops["unmapped_label"] += 1
            continue
        out.append({**sp, "label": LABEL_MAP[lb]})
    return out


def resolve_overlaps(spans, drops, reason="overlap"):
    """Giữ span dài nhất; hoà thì span bắt đầu sớm hơn, rồi theo tên nhãn (ổn định)."""
    order = sorted(spans, key=lambda x: (-(x["end"] - x["start"]), x["start"], x["label"]))
    kept = []
    for sp in order:
        if any(sp["start"] < k["end"] and k["start"] < sp["end"] for k in kept):
            drops[reason] += 1
            drops[f"{reason}:{sp['label']}"] += 1
            continue
        kept.append(sp)
    return sorted(kept, key=lambda x: (x["start"], x["end"]))


# ---------------------------------------------------------------- che PII + dời offset
def merge_replacements(reps):
    """reps: list (start, end, token). Gộp các khoảng chồng/chạm nhau, token ưu tiên URL > EMAIL > PHONE > NAME."""
    reps = sorted(reps)
    out = []
    for s, e, tok in reps:
        if out and s < out[-1][1]:
            ps, pe, pt = out[-1]
            out[-1] = (ps, max(pe, e), pt if TOKEN_PRIORITY[pt] >= TOKEN_PRIORITY[tok] else tok)
        else:
            out.append((s, e, tok))
    return out


def apply_replacements(text, reps):
    """Trả về (text_mới, hàm map_start, hàm map_end). reps đã gộp, không chồng nhau."""
    pieces, new_starts = [], []   # new_starts[i] = vị trí mới của reps[i].start
    cur, delta = 0, 0
    for s, e, tok in reps:
        pieces.append(text[cur:s])
        new_starts.append(s + delta)
        pieces.append(tok)
        delta += len(tok) - (e - s)
        cur = e
    pieces.append(text[cur:])
    new_text = "".join(pieces)

    def shift(pos, side):
        d = 0
        for (s, e, tok), ns in zip(reps, new_starts):
            if pos <= s:
                if side == "end" and pos == s:
                    return pos + d       # end đúng tại đầu token: không bao token
                return pos + d
            if pos < e:                   # nằm trong vùng bị thay: mở rộng ra toàn bộ token
                return ns if side == "start" else ns + len(tok)
            if pos == e:
                return ns + len(tok)
            d += len(tok) - (e - s)
        return pos + d

    return new_text, shift


def expected_span_text(content, s, e, reps):
    """Văn bản span kỳ vọng sau khi che, tính độc lập với hàm shift (để kiểm tra chéo)."""
    for rs, re_, _ in reps:      # mở rộng biên nếu cắt ngang một vùng bị thay
        if rs < s < re_:
            s = rs
        if rs < e < re_:
            e = re_
    out, cur = [], s
    for rs, re_, tok in reps:
        if re_ <= s or rs >= e:
            continue
        out.append(content[cur:rs])
        out.append(tok)
        cur = re_
    out.append(content[cur:e])
    return "".join(out)


def name_variants(name):
    toks = [t for t in re.split(r"[\s.]+", name) if t]
    return toks


def mask_doc(content, spans, counters):
    reps = []
    # (a) theo span đã gán nhãn
    names = []
    for sp in spans:
        if sp["label"] == "profile_url":
            reps.append((sp["start"], sp["end"], "[URL]"))
        elif sp["label"] == "email":
            reps.append((sp["start"], sp["end"], "[EMAIL]"))
        elif sp["label"] == "person_name":
            reps.append((sp["start"], sp["end"], "[NAME]"))
            names.append(content[sp["start"]:sp["end"]])
    # tài liệu thiếu span tên: dòng đầu có dạng họ tên
    if not names:
        pos = 0
        for ln in content.split("\n")[:3]:
            if ln.strip() and looks_like_name(ln):
                s, e = trim(content, pos, pos + len(ln))
                reps.append((s, e, "[NAME]"))
                names.append(content[s:e])
                counters["name_from_first_line"] += 1
                break
            pos += len(ln) + 1
    # (b) theo regex
    for pat, tok, key in [(INDEED_URL, "[URL]", "url_indeed"), (URL, "[URL]", "url"), (EMAIL, "[EMAIL]", "email"),
                          (PHONE_GEN, "[PHONE]", "phone"), (PHONE_IN, "[PHONE]", "phone")]:
        for m in pat.finditer(content):
            s, e = m.start(), m.end()
            while e > s and content[e - 1] in ".,;)":
                e -= 1
            reps.append((s, e, tok))
            counters[f"mask_{key}"] += 1
    # (c) họ tên xuất hiện ở chỗ khác (không phân biệt hoa thường, khoảng trắng linh hoạt) + từng token >= 4 ký tự
    #     Token đơn lẻ nằm trong span đã gán nhãn khác (trường, công ty, địa điểm...) thì KHÔNG che,
    #     vd họ trùng tên trường đại học; họ tên đầy đủ thì che ở mọi nơi.
    #     (chỉ áp dụng cho span ngắn institution/company/location; skills_section/skill... vẫn che vì
    #     tên đệm/đầu trang hay nằm lẫn trong khối kỹ năng)
    other = [(sp["start"], sp["end"]) for sp in spans if sp["label"] in ("institution", "company", "location")]
    inside_other = lambda a, b: any(s <= a and b <= e for s, e in other)
    full_pats, tok_pats = set(), set()
    for nm in names:
        toks = name_variants(nm)
        if len(toks) >= 2:
            full_pats.add(r"(?<!\w)" + r"[\s.]+".join(re.escape(t) for t in toks) + r"(?!\w)")
        for t in toks:
            if len(t) >= 4 and t.isalpha():
                tok_pats.add(r"(?<!\w)" + re.escape(t) + r"(?!\w)")
    name_reps = []
    for pt in sorted(full_pats, key=len, reverse=True):
        name_reps += [(m.start(), m.end(), "[NAME]") for m in re.finditer(pt, content, re.I)]
    for pt in sorted(tok_pats, key=len, reverse=True):
        for m in re.finditer(pt, content, re.I):
            if inside_other(m.start(), m.end()):
                counters["name_token_kept_inside_other_span"] += 1
                continue
            name_reps.append((m.start(), m.end(), "[NAME]"))
    # "Ten Dem Ho": hai mảnh tên cách nhau 1-2 từ viết hoa (tên đệm) -> gộp cả cụm
    name_reps = merge_replacements(name_reps)
    merged = []
    for r in name_reps:
        if merged and re.fullmatch(r"[ \t]+(?:[A-Z][A-Za-z'-]*\.?[ \t]+){1,2}", content[merged[-1][1]:r[0]]):
            merged[-1] = (merged[-1][0], r[1], "[NAME]")
            counters["name_middle_merged"] += 1
        else:
            merged.append(r)
    reps += merged
    reps = merge_replacements(reps)
    for _, _, tok in reps:
        counters[f"masked_region{tok}"] += 1
    new_text, shift = apply_replacements(content, reps)

    new_spans, bad = [], 0
    own_token = {"person_name": "[NAME]", "profile_url": "[URL]", "email": "[EMAIL]"}
    for sp in spans:
        ns, ne = shift(sp["start"], "start"), shift(sp["end"], "end")
        txt = new_text[ns:ne]
        exp = expected_span_text(content, sp["start"], sp["end"], reps)
        if txt != exp or not txt.strip():
            bad += 1
            continue
        if txt in TOKEN_PRIORITY and own_token.get(sp["label"]) != txt:
            # vd nhãn Location gán nhầm lên URL indeed -> sau khi che chỉ còn '[URL]'
            counters[f"drop_span_is_mask_token:{sp['label']}"] += 1
            continue
        if txt != content[sp["start"]:sp["end"]]:
            counters["spans_changed_by_mask"] += 1
            counters[f"spans_changed_by_mask:{sp['label']}"] += 1
        new_spans.append({"start": ns, "end": ne, "label": sp["label"], "text": txt})
    return new_text, new_spans, bad, names, reps


# ---------------------------------------------------------------- trùng lặp & split
def find_duplicates(texts, threshold, names=None, same_name_threshold=0.8):
    """Gộp tài liệu trùng: chính xác, cosine >= threshold, hoặc cùng họ tên và cosine >= same_name_threshold
    (hai phiên bản CV của cùng một người). Trả về (groups, exact, near, same_person_groups)."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    norm = [re.sub(r"\s+", " ", t).strip().lower() for t in texts]
    parent = list(range(len(texts)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    exact, near = [], []
    first = {}
    for i, t in enumerate(norm):
        if t in first:
            exact.append((first[t], i))
            parent[find(i)] = find(first[t])
        else:
            first[t] = i
    X = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True).fit_transform(norm)
    S = cosine_similarity(X)
    names = names or [set() for _ in texts]
    ii, jj = np.where(np.triu(np.ones_like(S, dtype=bool), 1))
    same_person = []
    for i, j in zip(ii, jj):
        i, j = int(i), int(j)
        shared = bool(names[i] & names[j])
        if shared:
            same_person.append((i, j))
        if S[i, j] >= threshold or (shared and S[i, j] >= same_name_threshold):
            if norm[i] != norm[j]:
                near.append((i, j, round(float(S[i, j]), 4), "cosine" if S[i, j] >= threshold else "same_name"))
            ri, rj = find(i), find(j)
            if ri != rj:
                parent[max(ri, rj)] = min(ri, rj)
    groups = defaultdict(list)
    for i in range(len(texts)):
        groups[find(i)].append(i)
    return groups, exact, near, same_person


def doc_split(ids, seed=SEED, ratios=(0.8, 0.1, 0.1)):
    ids = sorted(ids)
    rng = np.random.default_rng(seed)
    perm = [ids[i] for i in rng.permutation(len(ids))]
    n_tr, n_va = int(round(ratios[0] * len(ids))), int(round(ratios[1] * len(ids)))
    return {d: ("train" if k < n_tr else "val" if k < n_tr + n_va else "test") for k, d in enumerate(perm)}


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default="data/raw/kaggle/dataturks__resume-entities-for-ner/Entity Recognition in Resumes.json")
    ap.add_argument("--out-dir", default="data/processed/ner")
    ap.add_argument("--near-dup", type=float, default=0.9, help="ngưỡng cosine TF-IDF ký tự để coi là gần trùng")
    ap.add_argument("--no-realign", action="store_true", help="không căn lại span lệch offset (bỏ luôn)")
    a = ap.parse_args()

    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    docs = load_docs(a.input)
    drops, raw_labels = Counter(), Counter()
    counters = Counter(); counters["realign_shift"] = Counter()
    stats = {"source": "dataturks/resume-entities-for-ner (indeed.com resumes)", "license": "unknown -> internal evaluation only",
             "seed": SEED, "input_docs": len(docs), "realign_enabled": not a.no_realign}

    cleaned = []
    for i, d in enumerate(docs):
        content = d["content"]
        spans = extract_spans(d, drops, raw_labels, not a.no_realign, counters)
        spans = relabel(spans, content, drops, counters)
        spans = resolve_overlaps(spans, drops)
        cleaned.append({"idx": i, "content": content, "spans": spans})
    stats["raw_span_points"] = int(sum(raw_labels.values()))
    stats["label_counts_before"] = dict(raw_labels.most_common())

    # trùng lặp tài liệu (trên văn bản gốc), giữ bản có nhiều span nhất
    doc_names = [{re.sub(r"\s+", " ", c["content"][sp["start"]:sp["end"]]).strip().lower()
                  for sp in c["spans"] if sp["label"] == "person_name"} for c in cleaned]
    groups, exact, near, same_person = find_duplicates([c["content"] for c in cleaned], a.near_dup, doc_names)
    keep_idx, dropped_docs = set(), []
    for g, members in groups.items():
        best = sorted(members, key=lambda k: (-len(cleaned[k]["spans"]), k))[0]
        keep_idx.add(best)
        dropped_docs += [m for m in members if m != best]
    stats["dedup"] = {"exact_duplicate_pairs": len(exact), "near_duplicate_pairs": len(near),
                      "near_duplicate_threshold": a.near_dup,
                      "near_pairs": [{"a": f"dt_{i:03d}", "b": f"dt_{j:03d}", "cosine": c, "rule": rule}
                                     for i, j, c, rule in near],
                      "docs_dropped": len(dropped_docs),
                      "dropped_doc_ids": [f"dt_{k:03d}" for k in sorted(dropped_docs)],
                      "spans_lost_with_dropped_docs": int(sum(len(cleaned[k]["spans"]) for k in dropped_docs))}

    # che PII + tính lại offset
    records, mask_fail, leftover_names = [], 0, 0
    for c in cleaned:
        if c["idx"] not in keep_idx:
            continue
        text, spans, bad, names, reps = mask_doc(c["content"], c["spans"], counters)
        mask_fail += bad
        spans = resolve_overlaps(spans, drops, reason="overlap_after_mask")
        # kiểm tra lại: mọi span khớp văn bản, không còn PII theo regex / tên gốc
        for sp in spans:
            assert text[sp["start"]:sp["end"]] == sp["text"], "offset sai sau khi che"
        for nm in names:
            if nm and re.search(re.escape(nm), text, re.I):
                leftover_names += 1
        records.append({"doc_id": f"dt_{c['idx']:03d}", "text": text, "spans": spans})
    drops["mask_offset_check_failed"] += mask_fail

    residual = Counter()
    for r in records:
        t = r["text"]
        residual["email"] += len(EMAIL.findall(t))
        residual["url_http_www"] += len(re.findall(r"https?://|www\.", t))
        residual["indeed"] += len(re.findall(r"ndeed\.com/r/", t))
        residual["phone_in"] += len(PHONE_IN.findall(t))
        residual["letters_glued_to_name_token"] += len(re.findall(r"\[NAME\][A-Za-z]|[A-Za-z]\[NAME\]", t))
    residual["original_name_strings_left"] = leftover_names

    # tài liệu còn lại nhưng cùng họ tên (khác nội dung) -> buộc cùng split
    kept_ids = {f"dt_{c['idx']:03d}" for c in cleaned if c["idx"] in keep_idx}
    grp = {d: d for d in kept_ids}
    for i, j in same_person:
        a_, b_ = f"dt_{i:03d}", f"dt_{j:03d}"
        if a_ in kept_ids and b_ in kept_ids:
            lo, hi = sorted([grp[a_], grp[b_]])
            for k in grp:
                if grp[k] == hi:
                    grp[k] = lo
    stats["dedup"]["same_person_kept_groups"] = sorted(
        sorted(k for k in grp if grp[k] == g) for g in set(grp.values()) if sum(1 for k in grp if grp[k] == g) > 1)
    split_g = doc_split(set(grp.values()))
    for r in records:
        r["split"] = split_g[grp[r["doc_id"]]]
    records.sort(key=lambda r: r["doc_id"])
    with open(out / "dataturks.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    after = Counter(sp["label"] for r in records for sp in r["spans"])
    per_split = defaultdict(Counter)
    for r in records:
        per_split[r["split"]]["docs"] += 1
        per_split[r["split"]]["spans"] += len(r["spans"])
        per_split[r["split"]].update(sp["label"] for sp in r["spans"])
    shifts = counters.pop("realign_shift")
    for k in [k for k in counters if k.startswith("drop_span_is_mask_token")]:
        v = counters.pop(k)
        drops[k.replace("drop_", "")] += v
        drops["span_is_mask_token"] += v
    stats.update({
        "output_docs": len(records),
        "output_spans": int(sum(after.values())),
        "label_counts_after": dict(after.most_common()),
        "label_map": LABEL_MAP,
        "dropped_spans_by_reason": {k: int(v) for k, v in sorted(drops.items())},
        "realigned_spans": int(counters.pop("realigned", 0)),
        "realign_shift_hist": dict(sorted(shifts.items(), key=lambda kv: int(kv[0]))),
        "processing_counters": {k: int(v) for k, v in sorted(counters.items())},
        "residual_pii_check": dict(residual),
        "split_docs": {k: per_split[k]["docs"] for k in ("train", "val", "test")},
        "split_label_counts": {k: dict(per_split[k]) for k in ("train", "val", "test")},
        "text_len": {"min": min(len(r["text"]) for r in records), "max": max(len(r["text"]) for r in records),
                     "median": float(np.median([len(r["text"]) for r in records]))},
        "notes": ["span end là exclusive (Python slicing)",
                  "person_name/profile_url/email span trỏ vào token đã che ([NAME]/[URL]/[EMAIL])",
                  "span chứa một phần vùng bị che được mở rộng để bao trọn token"],
    })
    with open(out / "dataturks_stats.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    print(f"Tài liệu: {len(docs)} -> {len(records)} | span: {stats['raw_span_points']} -> {stats['output_spans']}")
    print("Bỏ span:", stats["dropped_spans_by_reason"])
    print("Căn lại:", stats["realigned_spans"], "| split:", stats["split_docs"])
    print("PII còn sót:", dict(residual))
    print("Thống kê:", out / "dataturks_stats.json")


if __name__ == "__main__":
    main()
