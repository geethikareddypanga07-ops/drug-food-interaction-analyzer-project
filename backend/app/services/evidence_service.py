"""Real-time biomedical literature & regulatory evidence retrieval (NCBI PubMed, openFDA, Europe PMC, NIH MedlinePlus)."""

from __future__ import annotations

import re
import threading
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from typing import Any, Dict, List, Optional, Tuple

import requests

from app.core.config import settings

EVIDENCE_TYPES_ORDER = [
    "Direct clinical evidence",
    "Human observational evidence",
    "Mechanistic/laboratory evidence",
    "General background information",
    "No reliable evidence found",
]

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_BRACKET_RE = re.compile(r"\[([^\]]+)\]")
_WS_RE = re.compile(r"\s+")

_INTERACTION_KEYWORDS = (
    "interact",
    "coadminist",
    "co-administ",
    "concomitant",
    "pharmacokinetic",
    "pharmacodynamic",
    "bioavailab",
    "clearance",
    "metabolism",
    "inhibi",
    "induc",
    "auc",
    "cmax",
    "inr",
    "antagonis",
    "potenti",
    "toxicity",
    "food-drug",
    "drug-food",
    "food effect",
)

_MECHANISTIC_KEYWORDS = (
    "in vitro",
    "microsome",
    "hepatocyte",
    "caco-2",
    "recombinant",
    "rat",
    "rats",
    "mouse",
    "mice",
    "animal",
    "rabbit",
    "ic50",
    "ki ",
    "molecular docking",
    "cell line",
    "mechanism-based",
)

_CLINICAL_PUB_TYPES = {
    "randomized controlled trial",
    "clinical trial",
    "controlled clinical trial",
    "clinical study",
    "multicenter study",
    "pragmatic clinical trial",
}

_OBSERVATIONAL_PUB_TYPES = {
    "observational study",
    "case reports",
    "comparative study",
    "cohort study",
    "evaluation study",
}

_NEGATIVE_FINDING_HINTS = (
    "no significant",
    "did not significantly alter",
    "no clinically relevant",
    "no interaction",
    "minimal effect",
    "not associated with",
    "did not affect",
)

_POSITIVE_INTERACTION_HINTS = (
    "significantly increased",
    "significantly decreased",
    "significantly reduced",
    "avoid",
    "contraindicated",
    "antagonizes",
    "markedly increased",
    "severe",
    "inhibit",
)


def _clean_text(text: Optional[str]) -> str:
    if not text:
        return ""
    stripped = _HTML_TAG_RE.sub(" ", unescape(text))
    return _WS_RE.sub(" ", stripped).strip()


def _normalize_food_search_term(food_name: str, provenance: Optional[Dict[str, Any]] = None) -> str:
    """Normalizes Phenol-Explorer names like 'Tea [Green], infusion' or 'Apple [Dessert], whole, raw'."""
    raw = (food_name or "").strip()
    if not raw:
        return ""

    # If Phenol-Explorer formatted 'Base [Qualifier], form', combine clean parts when useful
    lower_raw = raw.lower()
    if lower_raw.startswith("tea [green]"):
        return "green tea"
    if lower_raw.startswith("tea [black]"):
        return "black tea"
    if lower_raw.startswith("orange [sweet]"):
        return "sweet orange"

    no_brackets = _BRACKET_RE.sub("", raw)
    # Remove Phenol-Explorer trailing preparation descriptors
    first_clause = no_brackets.split(",")[0].strip()
    cleaned = re.sub(r"\b(whole|raw|juice|infusion|peeled|unpeeled)\b", "", first_clause, flags=re.I)
    cleaned = _WS_RE.sub(" ", cleaned).strip(" ,;-")
    if cleaned:
        return cleaned

    if provenance and provenance.get("scientific_name"):
        return str(provenance["scientific_name"]).strip()
    return first_clause or raw


def _normalize_drug_search_term(drug_name: str, provenance: Optional[Dict[str, Any]] = None) -> str:
    raw = (drug_name or "").strip()
    if not raw:
        return ""
    for suffix in (" sodium", " hydrochloride", " hcl", " sulfate", " tartrate", " maleate", " potassium"):
        if raw.lower().endswith(suffix):
            return raw[: -len(suffix)].strip()
    if provenance and provenance.get("name"):
        p_name = str(provenance["name"]).strip()
        if p_name and len(p_name) < 60:
            return p_name
    return raw


def _looks_like_raw_smiles(term: str) -> bool:
    if not term:
        return True
    if any(ch in term for ch in ("=", "#", "@", "[", "]")) and " " not in term:
        return True
    if len(term) > 35 and " " not in term and any(c.isdigit() for c in term):
        return True
    return False


def _term_matches_text(term: str, haystack: str) -> bool:
    t = (term or "").lower().strip()
    h = (haystack or "").lower()
    if not t or not h:
        return False
    if t in h:
        return True
    tokens = [w for w in re.split(r"[\s\-/,]+", t) if len(w) >= 3]
    return bool(tokens) and all(tok in h for tok in tokens)


class EvidenceService:
    """Retrieves, classifies, and caches real literature and FDA label evidence."""

    def __init__(self) -> None:
        self._cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}
        self._lock = threading.Lock()

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()

    def _get_cached(self, key: str) -> Optional[Dict[str, Any]]:
        ttl = max(0, int(settings.EVIDENCE_CACHE_TTL_SECONDS))
        if ttl <= 0:
            return None
        with self._lock:
            entry = self._cache.get(key)
            if not entry:
                return None
            ts, payload = entry
            if time.time() - ts > ttl:
                del self._cache[key]
                return None
            return dict(payload)

    def _set_cached(self, key: str, payload: Dict[str, Any]) -> None:
        ttl = max(0, int(settings.EVIDENCE_CACHE_TTL_SECONDS))
        if ttl <= 0:
            return
        with self._lock:
            self._cache[key] = (time.time(), dict(payload))

    def _fetch_pubmed(
        self, drug_term: str, food_term: str, timeout: float
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        status: Dict[str, Any] = {"source": "NCBI PubMed", "status": "ok", "count": 0}
        items: List[Dict[str, Any]] = []
        if _looks_like_raw_smiles(drug_term) or _looks_like_raw_smiles(food_term):
            status["status"] = "skipped_smiles"
            return items, status

        base_params: Dict[str, Any] = {"db": "pubmed", "retmode": "json"}
        if settings.NCBI_API_KEY:
            base_params["api_key"] = settings.NCBI_API_KEY

        try:
            # 1. Exact pair + interaction context query first
            pair_query = (
                f'("{drug_term}"[Title/Abstract] AND "{food_term}"[Title/Abstract]) '
                f'AND (interaction[Title/Abstract] OR pharmacokinetic[Title/Abstract] '
                f'OR pharmacodynamic[Title/Abstract] OR bioavailability[Title/Abstract] '
                f'OR metabolism[Title/Abstract] OR "drug-food"[Title/Abstract] OR clinical[Title/Abstract])'
            )
            r1 = requests.get(
                "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
                params={**base_params, "term": pair_query, "retmax": 6, "sort": "relevance"},
                timeout=timeout,
            )
            r1.raise_for_status()
            pmids = r1.json().get("esearchresult", {}).get("idlist", []) or []

            # 2. If few results, try broader pair Title/Abstract co-occurrence
            if len(pmids) < 3:
                broad_query = f'"{drug_term}"[Title/Abstract] AND "{food_term}"[Title/Abstract]'
                r2 = requests.get(
                    "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
                    params={**base_params, "term": broad_query, "retmax": 4, "sort": "relevance"},
                    timeout=timeout,
                )
                if r2.status_code == 200:
                    for pid in r2.json().get("esearchresult", {}).get("idlist", []) or []:
                        if pid not in pmids:
                            pmids.append(pid)

            pmids = pmids[:6]
            if not pmids:
                # 3. Try drug food-interaction background paper (strictly tagged General background)
                bg_query = f'"{drug_term}"[Title/Abstract] AND ("food-drug interaction"[Title/Abstract] OR "drug-food interaction"[Title/Abstract])'
                r3 = requests.get(
                    "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
                    params={**base_params, "term": bg_query, "retmax": 2, "sort": "relevance"},
                    timeout=timeout,
                )
                if r3.status_code == 200:
                    pmids = (r3.json().get("esearchresult", {}).get("idlist", []) or [])[:2]

            if not pmids:
                return items, status

            fetch_params: Dict[str, Any] = {
                "db": "pubmed",
                "id": ",".join(pmids),
                "retmode": "xml",
            }
            if settings.NCBI_API_KEY:
                fetch_params["api_key"] = settings.NCBI_API_KEY
            rf = requests.get(
                "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi",
                params=fetch_params,
                timeout=timeout,
            )
            rf.raise_for_status()

            root = ET.fromstring(rf.text)
            for article_node in root.findall(".//PubmedArticle"):
                parsed = self._parse_pubmed_article(article_node, drug_term, food_term)
                if parsed:
                    items.append(parsed)

            status["count"] = len(items)
        except Exception as exc:
            status["status"] = "unavailable"
            status["error"] = str(exc)

        return items, status

    def _parse_pubmed_article(
        self, node: ET.Element, drug_term: str, food_term: str
    ) -> Optional[Dict[str, Any]]:
        pmid = _clean_text(node.findtext(".//MedlineCitation/PMID"))
        title = _clean_text("".join(node.find(".//ArticleTitle").itertext())) if node.find(".//ArticleTitle") is not None else ""
        if not pmid or not title:
            return None

        authors: List[str] = []
        for author in node.findall(".//AuthorList/Author"):
            last = _clean_text(author.findtext("LastName"))
            init = _clean_text(author.findtext("Initials"))
            coll = _clean_text(author.findtext("CollectiveName"))
            if last:
                authors.append(f"{last} {init}".strip())
            elif coll:
                authors.append(coll)
        if len(authors) > 3:
            author_str = f"{', '.join(authors[:3])} et al."
        elif authors:
            author_str = ", ".join(authors)
        else:
            journal = _clean_text(node.findtext(".//Journal/Title")) or "PubMed Indexed Author(s)"
            author_str = journal

        year = (
            _clean_text(node.findtext(".//Journal/JournalIssue/PubDate/Year"))
            or _clean_text(node.findtext(".//Journal/JournalIssue/PubDate/MedlineDate"))[:4]
            or "Unknown"
        )
        year_match = re.search(r"\b(19|20)\d{2}\b", year)
        pub_year = int(year_match.group(0)) if year_match else None

        doi = None
        for aid in node.findall(".//PubmedData/ArticleIdList/ArticleId"):
            if aid.attrib.get("IdType") == "doi" and aid.text:
                doi = aid.text.strip()
                break

        abs_parts: List[str] = []
        for abst in node.findall(".//Abstract/AbstractText"):
            txt = _clean_text("".join(abst.itertext()))
            if not txt:
                continue
            label = abst.attrib.get("Label")
            abs_parts.append(f"{label}: {txt}" if label else txt)
        abstract_text = " ".join(abs_parts).strip()

        pub_types = [
            _clean_text(pt.text).lower()
            for pt in node.findall(".//PublicationTypeList/PublicationType")
            if pt.text
        ]

        combined_text = f"{title} {abstract_text}".lower()
        has_drug = _term_matches_text(drug_term, combined_text)
        has_food = _term_matches_text(food_term, combined_text)
        has_interaction_context = any(kw in combined_text for kw in _INTERACTION_KEYWORDS)
        directly_discusses_pair = bool(has_drug and has_food and has_interaction_context)

        is_mechanistic = any(kw in combined_text for kw in _MECHANISTIC_KEYWORDS) and not any(
            pt in _CLINICAL_PUB_TYPES for pt in pub_types
        )

        if not directly_discusses_pair:
            evidence_type = "General background information"
        elif any(pt in _CLINICAL_PUB_TYPES for pt in pub_types):
            evidence_type = "Direct clinical evidence"
        elif is_mechanistic:
            evidence_type = "Mechanistic/laboratory evidence"
        elif any(pt in _OBSERVATIONAL_PUB_TYPES for pt in pub_types) or "review" in " ".join(pub_types):
            evidence_type = "Human observational evidence"
        elif any(w in combined_text for w in ("patient", "human", "volunteer", "healthy subjects", "cohort", "case report")):
            evidence_type = "Human observational evidence"
        else:
            evidence_type = "Mechanistic/laboratory evidence"

        journal_title = _clean_text(node.findtext(".//Journal/ISOAbbreviation")) or _clean_text(node.findtext(".//Journal/Title")) or "PubMed"
        summary_base = abstract_text if abstract_text else f"Published in {journal_title}. No abstract provided in PubMed record."
        if len(summary_base) > 380:
            summary_base = summary_base[:377].rsplit(" ", 1)[0] + "..."

        return {
            "id": f"PMID:{pmid}",
            "title": title,
            "authors_or_organization": author_str,
            "year": pub_year,
            "source_name": "NCBI PubMed",
            "source_type": "Peer-Reviewed Literature" if "review" not in " ".join(pub_types) else "Peer-Reviewed Review",
            "evidence_type": evidence_type,
            "summary": summary_base,
            "pmid": pmid,
            "doi": doi,
            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            "doi_url": f"https://doi.org/{doi}" if doi else None,
            "directly_discusses_pair": directly_discusses_pair,
            "publication_types": pub_types,
            "raw_excerpt": f"{title}. {abstract_text}"[:1200],
        }

    def _fetch_openfda(
        self, drug_term: str, food_term: str, timeout: float
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        status: Dict[str, Any] = {"source": "Official FDA Drug Labels", "status": "ok", "count": 0}
        items: List[Dict[str, Any]] = []
        if _looks_like_raw_smiles(drug_term):
            status["status"] = "skipped_smiles"
            return items, status

        try:
            base_params: Dict[str, Any] = {"limit": 2}
            if settings.OPENFDA_API_KEY:
                base_params["api_key"] = settings.OPENFDA_API_KEY

            label_data: Optional[Dict[str, Any]] = None
            pair_matched = False

            if not _looks_like_raw_smiles(food_term):
                r_pair = requests.get(
                    "https://api.fda.gov/drug/label.json",
                    params={
                        **base_params,
                        "search": f'openfda.generic_name:"{drug_term}" AND "{food_term}"',
                    },
                    timeout=timeout,
                )
                if r_pair.status_code == 200:
                    results = r_pair.json().get("results") or []
                    if results:
                        label_data = results[0]
                        pair_matched = True

            if label_data is None:
                r_gen = requests.get(
                    "https://api.fda.gov/drug/label.json",
                    params={**base_params, "search": f'openfda.generic_name:"{drug_term}"'},
                    timeout=timeout,
                )
                if r_gen.status_code == 200:
                    results = r_gen.json().get("results") or []
                    if results:
                        label_data = results[0]

            if not label_data:
                return items, status

            openfda = label_data.get("openfda") or {}
            brand = (openfda.get("brand_name") or [drug_term.title()])[0]
            generic = (openfda.get("generic_name") or [drug_term.upper()])[0]
            manufacturer = (openfda.get("manufacturer_name") or ["U.S. Food & Drug Administration (FDA)"])[0]
            set_id = label_data.get("set_id") or (openfda.get("spl_set_id") or [None])[0]
            eff_time = str(label_data.get("effective_time") or "")
            year_val = int(eff_time[:4]) if len(eff_time) >= 4 and eff_time[:4].isdigit() else None

            sections_priority = [
                "food_drug_interactions",
                "drug_interactions",
                "warnings_and_cautions",
                "warnings",
                "dosage_and_administration",
                "clinical_pharmacology",
                "information_for_patients",
            ]

            best_snippet = ""
            direct_pair_in_label = False
            for sec in sections_priority:
                raw_sec = label_data.get(sec)
                if not raw_sec:
                    continue
                sec_text = _clean_text(" ".join(raw_sec) if isinstance(raw_sec, list) else str(raw_sec))
                if not _looks_like_raw_smiles(food_term) and _term_matches_text(food_term, sec_text):
                    direct_pair_in_label = True
                    best_snippet = self._extract_keyword_window(sec_text, food_term, max_len=420)
                    break

            if not best_snippet:
                # Look for general food mention inside drug_interactions or dosage_and_administration
                for sec in ("food_drug_interactions", "drug_interactions", "dosage_and_administration"):
                    raw_sec = label_data.get(sec)
                    if not raw_sec:
                        continue
                    sec_text = _clean_text(" ".join(raw_sec) if isinstance(raw_sec, list) else str(raw_sec))
                    if "food" in sec_text.lower() or "diet" in sec_text.lower() or "meal" in sec_text.lower():
                        kw = "food" if "food" in sec_text.lower() else ("diet" if "diet" in sec_text.lower() else "meal")
                        best_snippet = self._extract_keyword_window(sec_text, kw, max_len=360)
                        break

            if not best_snippet:
                fallback_sec = label_data.get("drug_interactions") or label_data.get("indications_and_usage") or []
                sec_text = _clean_text(" ".join(fallback_sec) if isinstance(fallback_sec, list) else str(fallback_sec))
                best_snippet = (sec_text[:340].rsplit(" ", 1)[0] + "...") if len(sec_text) > 340 else sec_text

            if not best_snippet:
                return items, status

            label_url = (
                f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={set_id}"
                if set_id
                else f"https://api.fda.gov/drug/label.json?search=id:{label_data.get('id')}"
            )

            items.append(
                {
                    "id": f"FDA:{set_id or label_data.get('id', drug_term)}",
                    "title": f"FDA Prescribing Information: {brand} ({generic})",
                    "authors_or_organization": f"FDA Drug Label · {manufacturer}",
                    "year": year_val,
                    "source_name": "FDA / DailyMed Official Label",
                    "source_type": "Official Regulatory Label",
                    "evidence_type": "Direct clinical evidence" if direct_pair_in_label else "General background information",
                    "summary": (
                        best_snippet
                        if direct_pair_in_label
                        else f"Official FDA label for {generic} (note: '{food_term}' was not specifically identified in interaction sections). Excerpt: {best_snippet}"
                    ),
                    "pmid": None,
                    "doi": None,
                    "url": label_url,
                    "doi_url": None,
                    "directly_discusses_pair": bool(pair_matched and direct_pair_in_label),
                    "publication_types": ["official drug label"],
                    "raw_excerpt": best_snippet,
                }
            )
            status["count"] = len(items)
        except Exception as exc:
            status["status"] = "unavailable"
            status["error"] = str(exc)

        return items, status

    def _fetch_europepmc(
        self,
        drug_term: str,
        food_term: str,
        seen_pmids: set[str],
        seen_dois: set[str],
        timeout: float,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        status: Dict[str, Any] = {"source": "Europe PMC", "status": "ok", "count": 0}
        items: List[Dict[str, Any]] = []
        if _looks_like_raw_smiles(drug_term) or _looks_like_raw_smiles(food_term):
            status["status"] = "skipped_smiles"
            return items, status

        try:
            q = f'"{drug_term}" AND "{food_term}" AND (interaction OR pharmacokinetic OR bioavailability)'
            resp = requests.get(
                "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
                params={"query": q, "resultType": "core", "pageSize": 5, "format": "json"},
                timeout=timeout,
            )
            resp.raise_for_status()
            rows = resp.json().get("resultList", {}).get("result", []) or []

            for row in rows:
                pmid = str(row.get("pmid") or "").strip() or None
                doi = str(row.get("doi") or "").strip() or None
                pmcid = str(row.get("pmcid") or "").strip() or None
                if pmid and pmid in seen_pmids:
                    continue
                if doi and doi.lower() in seen_dois:
                    continue

                title = _clean_text(row.get("title"))
                abstract_text = _clean_text(row.get("abstractText"))
                if not title:
                    continue

                combined = f"{title} {abstract_text}".lower()
                has_pair = _term_matches_text(drug_term, combined) and _term_matches_text(food_term, combined)
                has_ctx = any(kw in combined for kw in _INTERACTION_KEYWORDS)
                direct = bool(has_pair and has_ctx)

                pub_types = [str(pt).lower() for pt in (row.get("pubTypeList", {}).get("pubType") or [])]
                if not direct:
                    ev_type = "General background information"
                elif any(pt in _CLINICAL_PUB_TYPES for pt in pub_types) or "randomized" in combined or "clinical trial" in combined:
                    ev_type = "Direct clinical evidence"
                elif any(kw in combined for kw in _MECHANISTIC_KEYWORDS):
                    ev_type = "Mechanistic/laboratory evidence"
                else:
                    ev_type = "Human observational evidence"

                url = (
                    f"https://europepmc.org/article/MED/{pmid}"
                    if pmid
                    else (
                        f"https://europepmc.org/article/PMC/{pmcid}"
                        if pmcid
                        else (f"https://doi.org/{doi}" if doi else None)
                    )
                )
                if not url:
                    continue

                year_str = str(row.get("pubYear") or "")
                pub_year = int(year_str) if year_str.isdigit() else None
                summary = abstract_text or _clean_text(row.get("journalTitle")) or "Europe PMC biomedical record."
                if len(summary) > 360:
                    summary = summary[:357].rsplit(" ", 1)[0] + "..."

                items.append(
                    {
                        "id": f"EPMC:{pmid or pmcid or doi}",
                        "title": title.rstrip("."),
                        "authors_or_organization": _clean_text(row.get("authorString")) or "Europe PMC Indexed Authors",
                        "year": pub_year,
                        "source_name": "Europe PMC (PMC / NIH-linked)",
                        "source_type": "Peer-Reviewed Literature" if "review" not in " ".join(pub_types) else "Peer-Reviewed Review",
                        "evidence_type": ev_type,
                        "summary": summary,
                        "pmid": pmid,
                        "doi": doi,
                        "url": url,
                        "doi_url": f"https://doi.org/{doi}" if doi else None,
                        "directly_discusses_pair": direct,
                        "publication_types": pub_types,
                        "raw_excerpt": f"{title}. {abstract_text}"[:1200],
                    }
                )
                if pmid:
                    seen_pmids.add(pmid)
                if doi:
                    seen_dois.add(doi.lower())
                if len(items) >= 3:
                    break

            status["count"] = len(items)
        except Exception as exc:
            status["status"] = "unavailable"
            status["error"] = str(exc)

        return items, status

    def _fetch_medlineplus(self, drug_term: str, timeout: float) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        status: Dict[str, Any] = {"source": "NIH MedlinePlus", "status": "ok", "count": 0}
        items: List[Dict[str, Any]] = []
        if _looks_like_raw_smiles(drug_term):
            status["status"] = "skipped_smiles"
            return items, status

        try:
            resp = requests.get(
                "https://wsearch.nlm.nih.gov/ws/query",
                params={"db": "healthTopics", "term": drug_term, "retmax": 2},
                timeout=timeout,
            )
            resp.raise_for_status()
            root = ET.fromstring(resp.text)
            for doc in root.findall(".//document"):
                url = doc.attrib.get("url", "").strip()
                if not url:
                    continue
                title = ""
                snippet = ""
                for content in doc.findall("content"):
                    name = content.attrib.get("name", "")
                    txt = _clean_text("".join(content.itertext()))
                    if name == "title" and not title:
                        title = txt
                    elif name in ("FullSummary", "snippet") and not snippet:
                        snippet = txt
                if not title:
                    continue
                if len(snippet) > 340:
                    snippet = snippet[:337].rsplit(" ", 1)[0] + "..."
                items.append(
                    {
                        "id": f"NIH-MP:{title[:24]}",
                        "title": f"NIH MedlinePlus Topic: {title}",
                        "authors_or_organization": "NIH / National Library of Medicine (MedlinePlus)",
                        "year": None,
                        "source_name": "NIH MedlinePlus",
                        "source_type": "NIH Health Resource",
                        "evidence_type": "General background information",
                        "summary": snippet or "Official NIH MedlinePlus consumer health reference.",
                        "pmid": None,
                        "doi": None,
                        "url": url,
                        "doi_url": None,
                        "directly_discusses_pair": False,
                        "publication_types": ["nih health topic"],
                        "raw_excerpt": snippet,
                    }
                )
                break
            status["count"] = len(items)
        except Exception as exc:
            status["status"] = "unavailable"
            status["error"] = str(exc)

        return items, status

    @staticmethod
    def _extract_keyword_window(text: str, keyword: str, max_len: int = 380) -> str:
        low = text.lower()
        k = keyword.lower().strip()
        pos = low.find(k)
        if pos == -1:
            tokens = [w for w in re.split(r"[\s\-/,]+", k) if len(w) >= 3]
            for tok in tokens:
                pos = low.find(tok)
                if pos != -1:
                    break
        if pos == -1:
            return (text[:max_len].rsplit(" ", 1)[0] + "...") if len(text) > max_len else text
        start = max(0, pos - 90)
        end = min(len(text), start + max_len)
        window = text[start:end].strip()
        if start > 0:
            window = "..." + window
        if end < len(text):
            window = window.rsplit(" ", 1)[0] + "..."
        return window

    @staticmethod
    def _detect_disagreements_and_summary(
        items: List[Dict[str, Any]], drug_term: str, food_term: str
    ) -> Tuple[str, bool, Optional[str], str]:
        direct_items = [it for it in items if it.get("directly_discusses_pair")]
        human_clinical = any(
            it.get("evidence_type") in ("Direct clinical evidence", "Human observational evidence")
            for it in direct_items
        )

        # Rank strongest evidence type present
        present_types = {it["evidence_type"] for it in items}
        strongest = "No reliable evidence found"
        for etype in EVIDENCE_TYPES_ORDER:
            if etype == "No reliable evidence found":
                continue
            if etype in present_types:
                if etype == "General background information" and direct_items:
                    continue
                strongest = etype
                break

        if not direct_items:
            strongest = (
                "General background information"
                if items
                else "No reliable evidence found"
            )

        # Check for disagreement among directly relevant studies
        neg_hits: List[str] = []
        pos_hits: List[str] = []
        for it in direct_items:
            excerpt = str(it.get("raw_excerpt") or it.get("summary") or "").lower()
            has_neg = any(h in excerpt for h in _NEGATIVE_FINDING_HINTS)
            has_pos = any(h in excerpt for h in _POSITIVE_INTERACTION_HINTS)
            if has_neg:
                neg_hits.append(it["id"])
            if has_pos:
                pos_hits.append(it["id"])

        disagreement: Optional[str] = None
        if neg_hits and pos_hits:
            disagreement = (
                f"Retrieved sources for {drug_term} + {food_term} contain mixed findings "
                f"(sources indicating interaction/caution: {', '.join(pos_hits[:2])}; "
                f"sources reporting minimal or no significant effect: {', '.join(neg_hits[:2])})."
            )

        if not direct_items:
            overview = (
                f"No reliable direct clinical or pair-specific interaction evidence was found for "
                f"{drug_term} with {food_term} across queried biomedical databases. "
                + (
                    "Only general background drug information was retrieved and does NOT confirm or rule out an interaction for this pair."
                    if items
                    else "Absence of published evidence does NOT prove safety or lack of interaction."
                )
            )
        elif human_clinical:
            overview = (
                f"Found {len(direct_items)} directly relevant record(s) for {drug_term} + {food_term}, "
                f"including clinical/human evidence ({strongest}). Review the primary citations and clinical warnings below."
            )
        else:
            overview = (
                f"Found {len(direct_items)} directly relevant record(s) for {drug_term} + {food_term}, "
                f"currently limited to mechanistic/laboratory findings without confirmed clinical trial proof."
            )

        return strongest, human_clinical, disagreement, overview

    def search_evidence(
        self,
        drug_name: str,
        food_name: str,
        drug_provenance: Optional[Dict[str, Any]] = None,
        food_provenance: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Retrieves real evidence concurrently across PubMed, openFDA, Europe PMC, and MedlinePlus."""
        drug_term = _normalize_drug_search_term(drug_name, drug_provenance)
        food_term = _normalize_food_search_term(food_name, food_provenance)

        cache_key = f"{drug_term.lower()}||{food_term.lower()}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            cached["cached"] = True
            return cached

        timeout = float(settings.EVIDENCE_REQUEST_TIMEOUT)

        with ThreadPoolExecutor(max_workers=3) as pool:
            f_pubmed = pool.submit(self._fetch_pubmed, drug_term, food_term, timeout)
            f_fda = pool.submit(self._fetch_openfda, drug_term, food_term, timeout)
            f_mlp = pool.submit(self._fetch_medlineplus, drug_term, timeout)

            pubmed_items, pubmed_status = f_pubmed.result()
            fda_items, fda_status = f_fda.result()
            mlp_items, mlp_status = f_mlp.result()

        seen_pmids = {it["pmid"] for it in pubmed_items if it.get("pmid")}
        seen_dois = {str(it["doi"]).lower() for it in pubmed_items if it.get("doi")}
        epmc_items, epmc_status = self._fetch_europepmc(
            drug_term, food_term, seen_pmids, seen_dois, timeout
        )

        # Put FDA official direct evidence first, then PubMed/EuropePMC sorted by evidence rank, then background
        rank_map = {name: i for i, name in enumerate(EVIDENCE_TYPES_ORDER)}
        all_items = fda_items + pubmed_items + epmc_items + mlp_items
        all_items.sort(
            key=lambda it: (
                0 if it.get("directly_discusses_pair") else 1,
                rank_map.get(it.get("evidence_type", "General background information"), 9),
                0 if it.get("source_type") == "Official Regulatory Label" else 1,
            )
        )

        for it in all_items:
            it.pop("raw_excerpt", None)

        strongest, human_clinical, disagreement, overview = self._detect_disagreements_and_summary(
            fda_items + pubmed_items + epmc_items + mlp_items, drug_term, food_term
        )

        counts_by_type = {etype: 0 for etype in EVIDENCE_TYPES_ORDER}
        for it in all_items:
            et = it.get("evidence_type")
            if et in counts_by_type:
                counts_by_type[et] += 1
        if strongest == "No reliable evidence found":
            counts_by_type["No reliable evidence found"] = 1

        payload: Dict[str, Any] = {
            "drug_query": drug_term,
            "food_query": food_term,
            "original_drug_name": drug_name,
            "original_food_name": food_name,
            "strongest_evidence_type": strongest,
            "human_clinical_evidence_exists": human_clinical,
            "direct_pair_count": sum(1 for it in all_items if it.get("directly_discusses_pair")),
            "total_results": len(all_items),
            "counts_by_type": counts_by_type,
            "source_disagreement": disagreement,
            "evidence_summary": overview,
            "items": all_items,
            "source_statuses": [pubmed_status, fda_status, epmc_status, mlp_status],
            "cached": False,
        }
        self._set_cached(cache_key, payload)
        return payload


evidence_service = EvidenceService()
