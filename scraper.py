#!/usr/bin/env python3
import argparse, json, os, sys, time, re
from datetime import datetime
from urllib.parse import urljoin, urlparse
import pandas as pd
from tqdm import tqdm
from extractors.bracis_ojs import BracisOJSExtractor

def ensure_dirs():
    os.makedirs("data/raw", exist_ok=True)
    os.makedirs("data/processed", exist_ok=True)

def issue_id_from_url(url: str) -> str:
    # .../issue/view/1454 -> 1454
    m = re.search(r"/issue/view/(\d+)", url)
    return m.group(1) if m else "unknown"

def guess_year_from_issue(issue_url: str) -> int | None:
    # Tenta deduzir pelo HTML (feito no extractor) — aqui retorna None e deixa para o enrich
    return None

def main():
    parser = argparse.ArgumentParser(description="Extrai artigos de issues BRACIS (OJS/SBC) para CSV/JSONL")
    parser.add_argument("issue_urls", nargs="+", help="URLs das issues (ex.: https://sol.sbc.org.br/index.php/bracis/issue/view/1454)")
    parser.add_argument("--debug", action="store_true", help="Logs verbosos")
    args = parser.parse_args()

    ensure_dirs()
    extractor = BracisOJSExtractor(debug=args.debug)

    all_rows = []
    for issue_url in args.issue_urls:
        if args.debug: print(f"[DEBUG] Processando issue: {issue_url}", file=sys.stderr)
        articles = extractor.list_issue_articles(issue_url)
        # Enriquecer cada artigo com detalhes da página individual
        enriched = []
        for a in tqdm(articles, desc=f"Issue {issue_id_from_url(issue_url)}"):
            a2 = extractor.enrich_article(a)
            a2["scraped_at"] = datetime.utcnow().isoformat()
            enriched.append(a2)
            all_rows.append(a2)

        # Salva bruto da issue
        iid = issue_id_from_url(issue_url)
        year = enriched[0].get("year") if enriched else None
        raw_path = f"data/raw/{year or 'unknown'}_issue_{iid}.json"
        with open(raw_path, "w", encoding="utf-8") as f:
            json.dump(enriched, f, ensure_ascii=False, indent=2)

        if args.debug: print(f"[DEBUG] Gravado: {raw_path}", file=sys.stderr)

    if not all_rows:
        print("Nenhum artigo coletado. Verifique as URLs.", file=sys.stderr)
        sys.exit(2)

    # Consolidado
    df = pd.DataFrame(all_rows)
    # Ordena por ano desc, título
    if "year" in df.columns:
        df = df.sort_values(by=["year","title"], ascending=[False, True], na_position="last")
    out_csv = "data/processed/bracis_dataset.csv"
    out_jsonl = "data/processed/bracis_dataset.jsonl"
    df.to_csv(out_csv, index=False, encoding="utf-8")
    with open(out_jsonl, "w", encoding="utf-8") as f:
        for _, row in df.iterrows():
            rec = row.dropna().to_dict()
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"OK! CSV -> {out_csv}")
    print(f"OK! JSONL -> {out_jsonl}")

if __name__ == "__main__":
    main()
