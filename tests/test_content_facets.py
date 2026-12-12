"""AIO imports and curated concepts have different content contracts."""

from aimech.content_facets import record_vector


def test_curated_mapping_absence_requires_an_assessment():
    concept = {
        "origin": "curated", "aliases": ["Example"], "sources_count": 1,
        "aio_mappings": [], "aio_no_match": None,
        "claims": [{"evidence": [{"source_id": "missing-reference"}]}],
        "evidence_sources": [{"source_id": "article"}],
    }
    assert record_vector(concept) == "++?-"
    concept["aio_no_match"] = {"rationale": "Curator checked the candidates"}
    concept["claims"][0]["evidence"][0]["source_id"] = "article"
    assert record_vector(concept) == "++-+"


def test_imported_records_show_reverse_mappings_and_inapplicable_claims():
    imported = {"origin": "aio", "aliases": [], "sources_count": 0, "mapped_curated": []}
    assert record_vector(imported) == "---/"
    imported["mapped_curated"] = [{"id": "AIMech:Example"}]
    assert record_vector(imported) == "--+/"
