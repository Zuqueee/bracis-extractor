from __future__ import annotations
import re, time
from typing import List, Dict, Optional
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; BRACIS-Extractor/1.0; +https://example.org)"
}

def _get(url: str, timeout=30):
    r = requests.get(url, headers=HEADERS, timeout=timeout)
    r.raise_for_status()
    return r.text

def _clean_space(s: Optional[str]) -> Optional[str]:
    if s is None: return None
    s = re.sub(r"\s+", " ", s).strip()
    return s or None

def _split_authors(s: str) -> list[str]:
    # Divide por vírgulas e " e " comuns em PT
    if not s: return []
    # Alguns OJS usam ";" entre autores
    parts = re.split(r"\s*(;|,| e )\s*", s)
    # Mantém apenas nomes (não os separadores)
    names = [p for p in parts if p and p not in [";", ",", " e "]]
    return [n.strip() for n in names if n.strip()]

class BracisOJSExtractor:
    """
    Extrator específico para páginas OJS do BRACIS (sol.sbc.org.br).
    Contrato:
      - list_issue_articles(issue_url) -> lista de dicts com {issue_url, article_url, title, authors(list), section, year, venue}
      - enrich_article(article_dict) -> adiciona {abstract, keywords(list), pdf_url, doi, references_raw}
    """
    def __init__(self, debug: bool=False):
        self.debug = debug

    def list_issue_articles(self, issue_url: str) -> List[Dict]:
        html = _get(issue_url)
        soup = BeautifulSoup(html, "lxml")

        # Tenta deduzir ano e venue a partir do cabeçalho da issue
        year = None
        venue = None
        h1 = soup.find(["h1","h2"], class_=re.compile("page_title|title", re.I)) or soup.find("h1")
        if h1:
            m = re.search(r"(20\d{2})", h1.get_text(" ", strip=True))
            if m:
                year = int(m.group(1))
            venue = _clean_space(h1.get_text(" ", strip=True))

        # OJS lista seções com classes variadas; procurar links que levem a artigos
        articles = []
        # 1) Links que apontam para /article/view/XXXXX
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "/article/view/" in href:
                article_url = urljoin(issue_url, href)
                title = _clean_space(a.get_text(" ", strip=True))
                # Pula links de "PDF" que às vezes também são /article/view/
                if title and title.lower() in ["pdf", "view pdf", "download pdf"]:
                    continue
                # Sobe no DOM para tentar pegar autores/section próximos
                parent = a.find_parent(["div","li","td","tr","section","article"])
                authors = None
                section = None
                if parent:
                    # Procura um possível container de autores
                    auth_el = parent.find(class_=re.compile("(authors|meta)|(autores)", re.I))
                    if not auth_el:
                        # fallback: texto com "by" ou vírgulas após o título
                        next_text = parent.get_text(" ", strip=True)
                        # Remove o título do texto completo para evitar duplicação
                        if title and next_text.startswith(title):
                            next_text = next_text[len(title):]
                        # heurística simples: pega depois de "by" ou tudo que parece lista de nomes
                        m = re.search(r"by (.+)", next_text, flags=re.I)
                        if m:
                            authors = _split_authors(m.group(1))
                        else:
                            # Se tiver muitos nomes separados por vírgula
                            if next_text.count(",") >= 1 and len(next_text) < 300:
                                authors = _split_authors(next_text)
                    else:
                        authors = _split_authors(_clean_space(auth_el.get_text(" ", strip=True)) or "")

                    # Seção (ex.: Main Track, Short Papers, etc.)
                    sec_el = parent.find_previous(["h2","h3"])
                    if sec_el:
                        section = _clean_space(sec_el.get_text(" ", strip=True))

                record = {
                    "issue_url": issue_url,
                    "article_url": article_url,
                    "title": title or None,
                    "authors": authors or [],
                    "section": section,
                    "year": year,
                    "venue": venue,
                }
                # Evita duplicatas por múltiplos links ao mesmo artigo
                if not any(r["article_url"] == record["article_url"] for r in articles):
                    articles.append(record)

        if self.debug:
            print(f"[DEBUG] {len(articles)} artigos detectados em {issue_url}", flush=True)

        return articles

    def enrich_article(self, rec: Dict) -> Dict:
        # Abre a página do artigo e tenta capturar abstract/keywords/pdf/doi/referências
        try:
            html = _get(rec["article_url"])
        except Exception as e:
            if self.debug: print(f"[DEBUG] Falha ao abrir artigo {rec['article_url']}: {e}")
            return rec
        soup = BeautifulSoup(html, "lxml")

        # Title/Authors melhores (substitui se a página do artigo tiver dados mais limpos)
        page_title = soup.find("h1", class_=re.compile("page_title|title", re.I)) or soup.find("h1")
        if page_title:
            rec["title"] = _clean_space(page_title.get_text(" ", strip=True)) or rec.get("title")

        # Autores (OJS costuma ter .authors ou .item.authors)
        auth = soup.find(class_=re.compile("authors", re.I))
        if auth:
            # remove sufixos de afiliação se presentes
            authors_clean = _clean_space(auth.get_text(" ", strip=True))
            if authors_clean:
                rec["authors"] = [a.strip() for a in re.split(r"\s*,\s*", authors_clean) if a.strip()]

        # Abstract
        abstract = None
        abs_el = soup.find(id=re.compile("articleAbstract|abstract", re.I)) or soup.find(class_=re.compile("abstract", re.I))
        if abs_el:
            abstract = _clean_space(abs_el.get_text(" ", strip=True))
        rec["abstract"] = abstract

        # Keywords
        keywords = []
        key_el = soup.find(class_=re.compile("keywords", re.I))
        if key_el:
            # palavras separadas por ; ou ,
            ks = re.split(r"[;,]", _clean_space(key_el.get_text(" ", strip=True)) or "")
            keywords = [k.strip() for k in ks if k.strip()]
        rec["keywords"] = keywords

        # DOI
        doi = None
        doi_el = soup.find(string=re.compile(r"doi\.org/|^DOI:", re.I))
        if doi_el:
            s = doi_el if isinstance(doi_el, str) else doi_el.get_text(" ", strip=True)
            m = re.search(r"(10\.\d{4,9}/[-._;()/:A-Z0-9]+)", s, flags=re.I)
            if m: doi = m.group(1)
        rec["doi"] = doi

        # PDF link
        pdf_url = None
        for a in soup.find_all("a", href=True):
            txt = (a.get_text(" ", strip=True) or "").lower()
            if "pdf" in txt or "download" in txt:
                if "/article/view/" in a["href"] or "/article/download/" in a["href"]:
                    pdf_url = urljoin(rec["article_url"], a["href"])
                    break
        rec["pdf_url"] = pdf_url

        # Referências (se a página listar)
        refs_text = None
        refs_section = soup.find(id=re.compile("articleCitations|references", re.I)) or soup.find(class_=re.compile("references|citation_list", re.I))
        if refs_section:
            refs_text = refs_section.get_text("\n", strip=True)
        rec["references_raw"] = refs_text

        # Tenta ano/venue mais confiável se houver no cabeçalho do artigo
        header = soup.find(class_=re.compile("published", re.I)) or soup.find(string=re.compile(r"Published", re.I))
        if header:
            m = re.search(r"(20\d{2})", header if isinstance(header, str) else header.get_text(" ", strip=True))
            if m:
                rec["year"] = int(m.group(1))

        return rec
