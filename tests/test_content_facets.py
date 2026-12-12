"""AIO imports and curated concepts have different content contracts."""

from jinja2 import Environment, FileSystemLoader

from aimech.content_facets import record_vector
from scripts.render_pages import TEMPLATES_DIR, curie_url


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


def test_detail_distinguishes_unassessed_from_explicit_no_match():
    env = Environment(loader=FileSystemLoader(TEMPLATES_DIR), autoescape=True)
    env.filters["curie_url"] = curie_url
    template = env.get_template("curated_concept.html")
    concept = {"id": "AIMech:Example", "name": "Example", "aio_mappings": [],
               "curation": {}, "claims": [], "evidence_sources": [], "aio_no_match": None}
    unknown = template.render(c=concept)
    assert '>Mapping not assessed</text>' in unknown
    assert 'AIO mapping not assessed"' in unknown
    concept["aio_no_match"] = {"rationale": "No matching class in this snapshot"}
    assessed = template.render(c=concept)
    assert '>No-match assessed</text>' in assessed
    assert 'Explicit AIO Snapshot Assessment: No Match' in assessed
