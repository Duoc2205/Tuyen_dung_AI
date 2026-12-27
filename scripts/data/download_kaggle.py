"""Tải 3 bộ CV Kaggle (không cần API token) vào data/raw/kaggle/<owner>__<slug>/. Bỏ qua bộ đã có.

  python scripts/data/download_kaggle.py
"""
import io, json, urllib.request, zipfile
from pathlib import Path

DATASETS = ["snehaanbhawal/resume-dataset", "saugataroyarghya/resume-dataset", "dataturks/resume-entities-for-ner"]
API = "https://www.kaggle.com/api/v1/datasets"


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "python-urllib"}), timeout=600) as r:
        return r.read()


def main():
    for ref in DATASETS:
        out = Path("data/raw/kaggle") / ref.replace("/", "__")
        if (out / "metadata.json").exists():
            print("đã có:", out); continue
        out.mkdir(parents=True, exist_ok=True)
        (out / "metadata.json").write_bytes(get(f"{API}/view/{ref}"))
        with zipfile.ZipFile(io.BytesIO(get(f"{API}/download/{ref}"))) as z:
            for m in z.namelist():  # chặn đường dẫn thoát khỏi thư mục đích
                if Path(m).is_absolute() or ".." in Path(m).parts:
                    raise ValueError(f"đường dẫn nguy hiểm trong zip: {m}")
            z.extractall(out)
        print("đã tải:", ref, "->", out, "| license:", json.loads((out / "metadata.json").read_text(encoding="utf-8")).get("licenseNameNullable"))


if __name__ == "__main__":
    main()
