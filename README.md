# BRACIS Proceedings Extractor (OJS)
Extrai metadados dos anais do BRACIS (OJS/SBC) para uma **base de dados** em CSV e JSONL.

## O que ele coleta
- `year`, `venue`, `issue_url`, `section` (quando disponível)
- `title`, `authors` (lista), `article_url`
- `abstract` (quando houver), `keywords` (lista quando houver)
- `pdf_url` (quando houver), `doi` (quando houver)
- `references_raw` (texto concatenado quando a página tiver referências)
- `scraped_at` (timestamp ISO)

## Como usar (passo a passo)
1) Crie um ambiente:
```bash
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# ou .venv\Scripts\activate no Windows
pip install -r requirements.txt
```
2) Rode o extrator passando **1 ou mais** URLs de *issue* dos anais (ex.: os 3 links que você mandou):
```bash
python scraper.py   https://sol.sbc.org.br/index.php/bracis/issue/view/1454   https://sol.sbc.org.br/index.php/bracis/issue/view/1247   https://sol.sbc.org.br/index.php/bracis/issue/view/888
```
3) Saídas geradas:
- `data/raw/{ano}_issue_{id}.json` – artigos como JSON bruto por issue
- `data/processed/bracis_dataset.csv` – dataset consolidado
- `data/processed/bracis_dataset.jsonl` – uma linha JSON por artigo

> **Dica:** Abra o CSV no Excel/Google Sheets ou importe o JSONL no seu pipeline do Lovable IA.

## Validação rápida (conferência manual)
- Abra alguns `article_url` e confirme `title`, `authors` e `pdf_url`.
- Verifique se o número de artigos bate com a página.
- Se algo falhar, rode com `--debug` e cole o log aqui para ajustarmos os seletores.

## Como adicionar novos extratores (ou outras conferências em OJS)
- Veja `extractors/bracis_ojs.py`: a classe implementa um contrato simples:
  - `list_issue_articles(issue_url) -> list[dict]`
  - `enrich_article(article_dict) -> article_dict`
- Para um novo site, crie outra classe em `extractors/` que respeite esse contrato e registre no `scraper.py`.
