"""Comprehensive tests for Interaction Management Assistant, Evidence Explorer, and PDF Analysis Report."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
import requests
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
for p in (str(BACKEND_DIR), str(REPO_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.main import app  # noqa: E402
from app.services.evidence_service import evidence_service  # noqa: E402
from app.services.management_service import SAFETY_NOTICE  # noqa: E402
from ml.features.extractor import MOE_INTERACTION_FEATURE_NAMES  # noqa: E402

client = TestClient(app)


class _MockHTTPResponse:
    def __init__(self, status_code: int = 200, json_data=None, text: str = ""):
        self.status_code = status_code
        self._json = json_data
        self.text = text

    def json(self):
        return self._json

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


def _make_pubmed_xml(pmid: str, title: str, abstract: str, pub_type: str = "Clinical Trial", doi: str = "10.1000/test"):
    return f"""<?xml version="1.0" encoding="utf-8"?>
<PubmedArticleSet>
  <PubmedArticle>
    <MedlineCitation>
      <PMID>{pmid}</PMID>
      <Article>
        <Journal>
          <ISOAbbreviation>Clin Pharmacol Ther</ISOAbbreviation>
          <JournalIssue><PubDate><Year>2022</Year></PubDate></JournalIssue>
          <Title>Clinical Pharmacology &amp; Therapeutics</Title>
        </Journal>
        <ArticleTitle>{title}</ArticleTitle>
        <Abstract><AbstractText>{abstract}</AbstractText></Abstract>
        <AuthorList>
          <Author><LastName>Smith</LastName><Initials>JA</Initials></Author>
          <Author><LastName>Lee</LastName><Initials>KM</Initials></Author>
        </AuthorList>
        <PublicationTypeList>
          <PublicationType>{pub_type}</PublicationType>
        </PublicationTypeList>
      </Article>
    </MedlineCitation>
    <PubmedData>
      <ArticleIdList>
        <ArticleId IdType="doi">{doi}</ArticleId>
      </ArticleIdList>
    </PubmedData>
  </PubmedArticle>
</PubmedArticleSet>"""


def _mock_sources_for_pair(mode: str):
    """Returns a deterministic requests.get dispatcher modeling realistic PubMed, FDA, EuropePMC, MedlinePlus."""

    def _dispatch(url: str, params=None, timeout=None, **kwargs):
        params = params or {}
        if "eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi" in url:
            term = str(params.get("term", "")).lower()
            if "sweet orange" in term or "orange juice" in term:
                return _MockHTTPResponse(200, {"esearchresult": {"idlist": ["10859150"]}})
            if mode == "warfarin_vitk":
                return _MockHTTPResponse(200, {"esearchresult": {"idlist": ["21234567"]}})
            if mode == "simvastatin_grapefruit":
                return _MockHTTPResponse(200, {"esearchresult": {"idlist": ["19876543"]}})
            if mode == "atorvastatin_caffeine":
                if "drug-food" in term:
                    return _MockHTTPResponse(200, {"esearchresult": {"idlist": []}})
                return _MockHTTPResponse(200, {"esearchresult": {"idlist": ["33334444"]}})
            return _MockHTTPResponse(200, {"esearchresult": {"idlist": []}})

        if "eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi" in url:
            ids = str(params.get("id", ""))
            if "10859150" in ids:
                return _MockHTTPResponse(
                    200,
                    text=_make_pubmed_xml(
                        "10859150",
                        "Grapefruit versus sweet orange juice furanocoumarin effects on CYP3A4.",
                        "Sweet orange juice lacked furanocoumarins bergamottin and did not inhibit intestinal CYP3A4.",
                        pub_type="Clinical Trial",
                        doi="10.1016/j.clpt.1999.01",
                    ),
                )
            if mode == "warfarin_vitk":
                return _MockHTTPResponse(
                    200,
                    text=_make_pubmed_xml(
                        "21234567",
                        "Dietary vitamin K interaction with warfarin anticoagulation stability.",
                        "Consistent dietary vitamin K intake stabilizes anticoagulation INR clearance and pharmacodynamic response.",
                        pub_type="Randomized Controlled Trial",
                        doi="10.1001/warfarin.2022",
                    ),
                )
            if mode == "simvastatin_grapefruit":
                return _MockHTTPResponse(
                    200,
                    text=_make_pubmed_xml(
                        "19876543",
                        "Grapefruit juice markedly increases plasma concentrations of simvastatin.",
                        "Grapefruit furanocoumarins inhibit intestinal CYP3A4 first-pass metabolism and increase simvastatin AUC bioavailability.",
                        pub_type="Clinical Trial",
                        doi="10.1001/simvastatin.2022",
                    ),
                )
            return _MockHTTPResponse(
                200,
                text=_make_pubmed_xml(
                    "33334444",
                    "Cardiovascular lifestyle patterns in patients taking atorvastatin and caffeine.",
                    "Observational cohort assessing dietary beverage questionnaires and blood pressure among clinic outpatients.",
                    pub_type="Observational Study",
                    doi="10.1001/obs.2022",
                ),
            )

        if "api.fda.gov/drug/label.json" in url:
            search = str(params.get("search", "")).lower()
            if mode == "warfarin_vitk" and "vitamin" in search:
                return _MockHTTPResponse(
                    200,
                    {
                        "results": [
                            {
                                "set_id": "fda-warfarin-setid-1",
                                "effective_time": "20230501",
                                "openfda": {
                                    "brand_name": ["COUMADIN"],
                                    "generic_name": ["WARFARIN SODIUM"],
                                    "manufacturer_name": ["Bristol-Myers Squibb"],
                                },
                                "drug_interactions": [
                                    "Vitamin K in food antagonizes the anticoagulant effect of warfarin; maintain a consistent daily dietary intake of vitamin K and monitor INR."
                                ],
                            }
                        ]
                    },
                )
            if mode == "simvastatin_grapefruit" and "grapefruit" in search:
                return _MockHTTPResponse(
                    200,
                    {
                        "results": [
                            {
                                "set_id": "fda-simva-setid-1",
                                "effective_time": "20230601",
                                "openfda": {
                                    "brand_name": ["ZOCOR"],
                                    "generic_name": ["SIMVASTATIN"],
                                    "manufacturer_name": ["Organon"],
                                },
                                "drug_interactions": [
                                    "Grapefruit juice contains furanocoumarins that inhibit CYP3A4 and markedly increase simvastatin exposure. Avoid grapefruit juice."
                                ],
                            }
                        ]
                    },
                )
            if mode == "atorvastatin_caffeine":
                if "caffeine" in search:
                    return _MockHTTPResponse(404, {"error": {"code": "NOT_FOUND"}})
                return _MockHTTPResponse(
                    200,
                    {
                        "results": [
                            {
                                "set_id": "fda-atorva-setid-1",
                                "effective_time": "20230701",
                                "openfda": {
                                    "brand_name": ["LIPITOR"],
                                    "generic_name": ["ATORVASTATIN CALCIUM"],
                                    "manufacturer_name": ["Pfizer"],
                                },
                                "dosage_and_administration": [
                                    "Atorvastatin can be administered as a single dose at any time of the day, with or without food."
                                ],
                            }
                        ]
                    },
                )
            return _MockHTTPResponse(404, {"error": {"code": "NOT_FOUND"}})

        if "europepmc/webservices/rest/search" in url:
            return _MockHTTPResponse(200, {"resultList": {"result": []}})

        if "wsearch.nlm.nih.gov/ws/query" in url:
            if mode == "none":
                return _MockHTTPResponse(200, text="<nlmSearchResult></nlmSearchResult>")
            return _MockHTTPResponse(
                200,
                text="""<?xml version="1.0" encoding="UTF-8"?>
<nlmSearchResult>
  <list>
    <document url="https://medlineplus.gov/druginfo/meds/a682277.html">
      <content name="title">Warfarin</content>
      <content name="FullSummary">NIH MedlinePlus consumer medication reference.</content>
    </document>
  </list>
</nlmSearchResult>""",
            )

        return _MockHTTPResponse(404, {})

    return _dispatch


@pytest.fixture(autouse=True)
def _clear_ev_cache():
    evidence_service.clear_cache()
    yield
    evidence_service.clear_cache()


def test_warfarin_vitamin_k_evidence_management_and_pdf_reuse():
    analysis = client.post(
        "/api/interactions/analyze",
        json={"drug_name": "Warfarin", "food_name": "Vitamin K"},
    ).json()

    with patch("app.services.evidence_service.requests.get", side_effect=_mock_sources_for_pair("warfarin_vitk")):
        ev_resp = client.post(
            "/api/interactions/evidence",
            json={
                "drug_name": "Warfarin",
                "food_name": "Vitamin K",
                "drug_provenance": analysis["drug_provenance"],
                "food_provenance": analysis["food_provenance"],
            },
        )
        assert ev_resp.status_code == 200
        ev = ev_resp.json()
        assert ev["strongest_evidence_type"] == "Direct clinical evidence"
        assert ev["human_clinical_evidence_exists"] is True
        assert ev["direct_pair_count"] >= 2
        urls = [it["url"] for it in ev["items"] if it.get("url")]
        assert any("pubmed.ncbi.nlm.nih.gov/21234567" in u for u in urls)
        assert any("dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=fda-warfarin-setid-1" in u for u in urls)

        # Management and PDF must reuse analysis without re-running ml_service.predict_interaction
        with patch("app.api.interactions.ml_service.predict_interaction") as spy_pred:
            mgmt_resp = client.post(
                "/api/interactions/management",
                json={"analysis_result": analysis, "evidence_result": ev},
            )
            assert mgmt_resp.status_code == 200
            mgmt = mgmt_resp.json()
            assert mgmt["safety_notice"] == SAFETY_NOTICE
            assert mgmt["interaction_summary"]["drug"] == analysis["drug"]
            assert mgmt["interaction_summary"]["research_probabilities"] == analysis["research_probabilities"]
            assert len(mgmt["questions_for_clinician"]) >= 3
            assert any(sg.get("source_url") for sg in mgmt["management_suggestions"])
            # Must never recommend stopping/changing medicine or inventing intervals
            flat_text = str(mgmt).lower()
            assert "stop taking" not in flat_text
            assert "4 to 6 hours" not in flat_text

            pdf_resp = client.post(
                "/api/interactions/report/pdf",
                json={"analysis_result": analysis, "evidence_result": ev, "management_result": mgmt},
            )
            assert pdf_resp.status_code == 200
            assert pdf_resp.headers["content-type"] == "application/pdf"
            assert pdf_resp.content.startswith(b"%PDF")
            assert len(pdf_resp.content) > 3000
            # Verify clickable URI annotations are embedded in the PDF bytes
            assert b"https://pubmed.ncbi.nlm.nih.gov/21234567/" in pdf_resp.content
            assert spy_pred.call_count == 0


def test_simvastatin_grapefruit_whole_food_management_and_pdf():
    analysis = client.post(
        "/api/interactions/analyze",
        json={"drug_name": "Simvastatin", "food_name": "Grapefruit"},
    ).json()
    assert analysis["is_whole_food"] is True
    assert analysis["predicted_class_id"] is None

    with patch(
        "app.services.evidence_service.requests.get",
        side_effect=_mock_sources_for_pair("simvastatin_grapefruit"),
    ):
        ev = client.post(
            "/api/interactions/evidence",
            json={"drug_name": "Simvastatin", "food_name": "Grapefruit"},
        ).json()
        assert ev["strongest_evidence_type"] == "Direct clinical evidence"
        assert ev["human_clinical_evidence_exists"] is True

        mgmt = client.post(
            "/api/interactions/management",
            json={"analysis_result": analysis, "evidence_result": ev},
        ).json()
        assert mgmt["interaction_summary"]["is_whole_food"] is True
        assert mgmt["interaction_summary"]["research_probabilities"] is None
        assert len(mgmt["alternative_foods"]) == 1
        assert "10859150" in mgmt["alternative_foods"][0]["source_url"]
        assert "rosuvastatin" not in str(mgmt).lower()
        assert "pravastatin" not in str(mgmt).lower()

        pdf_resp = client.post(
            "/api/interactions/report/pdf",
            json={"analysis_result": analysis, "evidence_result": ev, "management_result": mgmt},
        )
        assert pdf_resp.status_code == 200
        assert pdf_resp.content.startswith(b"%PDF")
        assert len(pdf_resp.content) > 4000


def test_atorvastatin_caffeine_limited_evidence_no_fake_alternatives():
    analysis = client.post(
        "/api/interactions/analyze",
        json={"drug_name": "Atorvastatin", "food_name": "Caffeine"},
    ).json()

    with patch(
        "app.services.evidence_service.requests.get",
        side_effect=_mock_sources_for_pair("atorvastatin_caffeine"),
    ):
        ev = client.post(
            "/api/interactions/evidence",
            json={"drug_name": "Atorvastatin", "food_name": "Caffeine"},
        ).json()
        assert ev["direct_pair_count"] == 0
        assert ev["strongest_evidence_type"] == "General background information"
        assert ev["human_clinical_evidence_exists"] is False

        mgmt = client.post(
            "/api/interactions/management",
            json={"analysis_result": analysis, "evidence_result": ev},
        ).json()
        assert mgmt["alternative_foods"] == []
        assert "no evidence-supported alternative" in mgmt["alternative_foods_note"].lower()
        assert mgmt["safety_notice"] == SAFETY_NOTICE


def test_multi_constituent_apple_whole_food_pdf_and_no_reliable_evidence_pair():
    # Apple [Dessert], whole, raw has 50+ Phenol-Explorer constituents
    apple_analysis = client.post(
        "/api/interactions/analyze",
        json={"drug_name": "Lisinopril", "food_name": "Apple [Dessert], whole, raw"},
    ).json()
    assert apple_analysis["is_whole_food"] is True
    assert apple_analysis["constituent_count"] >= 50

    with patch("app.services.evidence_service.requests.get", side_effect=_mock_sources_for_pair("none")):
        ev = client.post(
            "/api/interactions/evidence",
            json={"drug_name": "Lisinopril", "food_name": "Apple [Dessert], whole, raw"},
        ).json()
        # Normalization stripped "[Dessert], whole, raw" cleanly -> "Apple"
        assert ev["food_query"].lower() == "apple"
        assert ev["strongest_evidence_type"] == "No reliable evidence found"
        assert ev["human_clinical_evidence_exists"] is False
        assert ev["total_results"] == 0

        mgmt = client.post(
            "/api/interactions/management",
            json={"analysis_result": apple_analysis, "evidence_result": ev},
        ).json()
        assert mgmt["alternative_foods"] == []
        assert len(mgmt["questions_for_clinician"]) >= 3

        pdf_resp = client.post(
            "/api/interactions/report/pdf",
            json={"analysis_result": apple_analysis, "evidence_result": ev, "management_result": mgmt},
        )
        assert pdf_resp.status_code == 200
        assert pdf_resp.content.startswith(b"%PDF")
        assert len(pdf_resp.content) > 5000


def test_external_api_timeouts_fail_gracefully():
    with patch(
        "app.services.evidence_service.requests.get",
        side_effect=requests.Timeout("Simulated API timeout"),
    ):
        resp = client.post(
            "/api/interactions/evidence",
            json={"drug_name": "Warfarin", "food_name": "Vitamin K"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["strongest_evidence_type"] == "No reliable evidence found"
        assert data["total_results"] == 0
        assert all(st["status"] == "unavailable" for st in data["source_statuses"])
