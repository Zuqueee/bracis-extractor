import pandas as pd
from pathlib import Path

src = Path("data/processed/bracis_dataset.csv")
dst = Path("data/processed/bracis_dataset_clean.csv")
df = pd.read_csv(src)

df = df.drop_duplicates(subset=["article_url"])

def to_list(x):
    import pandas as pd, ast
    if pd.isna(x): return []
    if isinstance(x, str) and x.startswith("[") and x.endswith("]"):
        try:
            v = ast.literal_eval(x)
            return [str(i).strip() for i in v if str(i).strip()]
        except: pass
    return [i.strip() for i in str(x).replace(" e ", ",").replace(";", ",").split(",") if i.strip()]

def to_list_keys(x):
    import pandas as pd, ast
    if pd.isna(x): return []
    if isinstance(x, str) and x.startswith("[") and x.endswith("]"):
        try:
            v = ast.literal_eval(x)
            return [str(i).strip() for i in v if str(i).strip()]
        except: pass
    return [i.strip() for i in str(x).replace(";", ",").split(",") if i.strip()]

df["authors_list"]  = df["authors"].apply(to_list)
df["keywords_list"] = df["keywords"].apply(to_list_keys)

df["authors_str"]   = df["authors_list"].apply(lambda xs: "; ".join(xs))
df["keywords_str"]  = df["keywords_list"].apply(lambda xs: "; ".join(xs))
df["authors_count"] = df["authors_list"].apply(len)
df["first_author"]  = df["authors_list"].apply(lambda xs: xs[0] if xs else None)

df["has_pdf"]      = df["pdf_url"].notna()
df["has_doi"]      = df["doi"].notna()
df["has_abstract"] = df["abstract"].notna()

def norm_section(s):
    import pandas as pd
    if pd.isna(s): return None
    t = s.strip().lower()
    reps = {
        "main track": "Main Track",
        "short": "Short Papers",
        "short papers": "Short Papers",
        "applications": "Applications",
        "poster": "Posters",
        "posters": "Posters",
    }
    for k,v in reps.items():
        if k in t: return v
    return s.strip()

df["section_norm"] = df["section"].apply(norm_section)

cols = [
  "year","venue","section","section_norm","title",
  "authors_str","authors_count","first_author",
  "keywords_str","article_url","pdf_url","doi",
  "has_pdf","has_doi","has_abstract","scraped_at"
]
for c in cols:
    if c not in df.columns: df[c] = None

df = df[cols].sort_values(["year","section_norm","title"], ascending=[False, True, True], na_position="last")
dst.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(dst, index=False, encoding="utf-8")
print(f"OK -> {dst}")
