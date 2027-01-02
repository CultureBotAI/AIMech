"""The X-Mech website features: evidence and term links, curation history and
notice, schema reference, licence footer, downloads, not-found page, skip link,
feedback route, text-map coverage, visual alternatives and sibling routes.

Page-level tests read the committed pages/, which test_render_pages_check_passes
keeps identical to a fresh render, and scope each assertion to the section that
owns the feature: a page-wide "link X appears" passes when the same link
exists elsewhere on the page.
"""

from __future__ import annotations

import gzip
import hashlib
import importlib.util
import json
import posixpath
import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
import yaml
from jinja2 import Environment
from markupsafe import escape

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "pages"
TEMPLATES = ROOT / "src" / "aimech" / "templates"
CURATED = ROOT / "data" / "curated"
AIO = ROOT / "data" / "aio"
SITE = "https://culturebotai.github.io/AIMech/pages/"
REPO = "https://github.com/CultureBotAI/AIMech"


def load_script(name):
    spec = importlib.util.spec_from_file_location(f"aimech_{name}", ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render_pages = load_script("render_pages")


class Links(HTMLParser):
    """Anchors (href, text) and every href/src/action in an HTML fragment."""

    def __init__(self, html: str):
        super().__init__()
        self.anchors: list[tuple[str, str]] = []
        self.references: list[str] = []
        self._open: list[list] = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        for key in ("href", "src", "action"):
            if attrs.get(key) is not None:
                self.references.append(attrs[key])
        if tag == "a":
            self._open.append([attrs.get("href"), ""])

    def handle_data(self, data):
        for anchor in self._open:
            anchor[1] += data

    def handle_endtag(self, tag):
        if tag == "a" and self._open:
            href, text = self._open.pop()
            self.anchors.append((href, " ".join(text.split())))


def page(relative: str) -> str:
    return (PAGES / relative).read_text(encoding="utf-8")


def between(html: str, start: str, end: str) -> str:
    """The fragment from a template-owned start marker to the next end marker."""
    assert start in html, start
    rest = html[html.index(start):]
    return rest[: rest.index(end)] if end in rest else rest


def record(path: Path) -> dict:
    # libyaml when available: these tests read every record, and the pure-Python
    # loader would take most of a minute (export_records.load_records does the same).
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    return yaml.load(path.read_text(encoding="utf-8"), Loader=loader)


def autolink(text, *, own=None, pages=None, root="../"):
    env = Environment(autoescape=True)
    env.filters["autolink"] = render_pages.autolink
    return env.from_string("{{ v | autolink }}").render(
        v=text, c={"id": own} if own else None, page_by_id=pages or {}, root=root)


# --------------------------------------------------------------- evidence --

@pytest.mark.parametrize(("text", "token", "href"), [
    ("Kingma and Ba (arXiv:1412.6980v9).", "arXiv:1412.6980v9", "https://arxiv.org/abs/1412.6980v9"),
    ("(EMNLP 2022, arXiv:2205.11961)", "arXiv:2205.11961", "https://arxiv.org/abs/2205.11961"),
    ("arXiv math/0403022v2, p. 4", "arXiv math/0403022v2", "https://arxiv.org/abs/math/0403022v2"),
    ("the complete arXiv1603.09630v2 paper", "arXiv1603.09630v2", "https://arxiv.org/abs/1603.09630v2"),
    ("(2012, arXiv:1010.2731v1/v3, which", "arXiv:1010.2731v1", "https://arxiv.org/abs/1010.2731v1"),
    ("(8(2):2207-2241, DOI:10.1214/14-EJS950)", "DOI:10.1214/14-EJS950",
     "https://doi.org/10.1214/14-EJS950"),
    ("see doi:10.1016/S1571-0653(04)00333-6, p. 3", "doi:10.1016/S1571-0653(04)00333-6",
     "https://doi.org/10.1016/S1571-0653(04)00333-6"),
    ("audit of `DOI:10.1007/s10208-012-9135-7`): (1)", "DOI:10.1007/s10208-012-9135-7",
     "https://doi.org/10.1007/s10208-012-9135-7"),
    ("as **10.1099/ijs.0.02316-0** states", "10.1099/ijs.0.02316-0",
     "https://doi.org/10.1099/ijs.0.02316-0"),
    ("redirects to https://proceedings.neurips.cc/paper/2013/file/x-Paper.pdf.",
     "https://proceedings.neurips.cc/paper/2013/file/x-Paper.pdf",
     "https://proceedings.neurips.cc/paper/2013/file/x-Paper.pdf"),
    ("PMID:12345678 reports", "PMID:12345678", "https://pubmed.ncbi.nlm.nih.gov/12345678/"),
])
def test_autolink_links_the_reference_token_and_keeps_the_text(text, token, href):
    html = autolink(text)
    anchors = Links(html).anchors
    assert anchors == [(href, token)], html
    # Only the token became the anchor: the surrounding text is still there.
    assert re.sub(r"<[^>]+>", "", html) == str(escape(text))


@pytest.mark.parametrize(("text", "anchors"), [
    ("(https://a.example/x)-(https://b.example/y)",
     [("https://a.example/x", "https://a.example/x"), ("https://b.example/y", "https://b.example/y")]),
    ("see https://en.wikipedia.org/wiki/Foo_(bar).",
     [("https://en.wikipedia.org/wiki/Foo_(bar)", "https://en.wikipedia.org/wiki/Foo_(bar)")]),
    ("(10.1000/abc)-(DOI:10.1000/def)",
     [("https://doi.org/10.1000/abc", "10.1000/abc"), ("https://doi.org/10.1000/def", "DOI:10.1000/def")]),
])
def test_autolink_ends_a_token_at_a_parenthesis_it_never_opened(text, anchors):
    html = autolink(text)
    assert Links(html).anchors == anchors
    assert re.sub(r"<[^>]+>", "", html) == str(escape(text))


def test_autolink_ends_tokens_at_markdown_syntax():
    html = autolink("[10.1038/nature14539](https://doi.org/10.1038/nature14539) and `arXiv:1012.0621v3`")
    hrefs = [href for href, _ in Links(html).anchors]
    assert hrefs == ["https://doi.org/10.1038/nature14539", "https://doi.org/10.1038/nature14539",
                     "https://arxiv.org/abs/1012.0621v3"]
    assert not any(mark in href for href in hrefs for mark in ("%5D", "]", "`", "*", ")"))


@pytest.mark.parametrize("text", [
    "arXiv abstract page", "arxiv-abs source", "arXivv1 text", "Domain-Conditional PMI (AIMech:PMIDCDomain)",
    "Section 3, PDF p. 3, discrete NL[v](i) formula", "a 10.5 percent gain", "v10.1/x",
    "arXiv:1234.567890 is not an arXiv identifier",
])
def test_autolink_leaves_non_references_as_text(text):
    assert Links(autolink(text)).anchors == []


def test_autolink_escapes_record_text():
    html = autolink("<script>alert(1)</script> & 'q' \"x\" DOI:10.1234/x <b>")
    assert Links(html).anchors == [("https://doi.org/10.1234/x", "DOI:10.1234/x")]
    assert "<script>" not in html and "<b>" not in html
    assert "&lt;script&gt;" in html and "&amp;" in html and "&lt;b&gt;" in html


@pytest.mark.parametrize("text", [
    "Given <u, v> = 0 for all u in M_bar & R^p, ||.|| is a norm.",
    "Section 3.3, Algorithm 1 (`merge_with_quantization`), p. 5; it's \"exact\".",
    "",
])
def test_text_without_tokens_renders_as_plain_escaping(text):
    assert autolink(text) == str(escape(text))


def test_autolink_opens_record_curies_on_this_site_only():
    pages = {"AIMech:Adam": "curated/Adam.html", "AIO:Layer": "aio/Layer.html", "AIMech:SGD": "curated/SGD.html"}
    html = autolink("Unlike AIMech:Adam, AIMech:AdamW, AIMech:Unknown, AIMech:SGD, AIO:Layer and AIO:Elsewhere.",
                    own="AIMech:SGD", pages=pages)
    assert Links(html).anchors == [
        ("../curated/Adam.html", "AIMech:Adam"),
        ("../aio/Layer.html", "AIO:Layer"),
        ("https://w3id.org/aio/Elsewhere", "AIO:Elsewhere"),
    ]


@pytest.mark.parametrize(("value", "url"), [
    ("arXiv:1412.6980v9", "https://arxiv.org/abs/1412.6980v9"),
    ("arxiv:1904.09237v1", "https://arxiv.org/abs/1904.09237v1"),
    ("doi:10.1016/S0004-3702(98)00086-1", "https://doi.org/10.1016/S0004-3702(98)00086-1"),
    ("DOI:10.1214/aos/1018031", "https://doi.org/10.1214/aos/1018031"),
    ("10.1145/1273496.1273556", "https://doi.org/10.1145/1273496.1273556"),
    ("https://openreview.net/forum?id=x", "https://openreview.net/forum?id=x"),
    ("PMID:30000000", "https://pubmed.ncbi.nlm.nih.gov/30000000/"),
    ("TR-2002-119", None),
    ("slowbull/largebatch@ea8880af035222de0cbebcfa4d81d100a61ffb5a", None),
    ("pmlr-v15-larochelle11a", None),
])
def test_reference_url_resolves_only_references(value, url):
    assert render_pages.reference_url(value) == url


@pytest.mark.parametrize(("curie", "url"), [
    ("BFO:0000051", "http://purl.obolibrary.org/obo/BFO_0000051"),
    ("owl:Thing", "http://www.w3.org/2002/07/owl#Thing"),
    ("AIO:Layer", "https://w3id.org/aio/Layer"),
    ("NCIT:C16205", "https://bioregistry.io/NCIT:C16205"),
    ("AIMech:Adam", None),
    ("not a curie", None),
])
def test_curie_url_uses_the_resolver_map_then_bioregistry(curie, url):
    assert render_pages.curie_url(curie) == url


def test_record_pages_link_persistent_ids_and_definition_evidence():
    html = page("curated/Adam.html")
    row = between(html, '<tr id="source-original-paper">', "</tr>")
    assert ("https://arxiv.org/abs/1412.6980v9", "arXiv:1412.6980v9") in Links(row).anchors
    evidence = between(html, '<div class="definition-evidence">', "</ul>")
    doc = record(CURATED / "Adam.yaml")
    titles = {s["source_id"]: s["title"] for s in doc["evidence_sources"]}
    for citation in doc["definition_evidence"]:
        assert (f"#source-{citation['source_id']}", titles[citation["source_id"]]) in Links(evidence).anchors
        assert str(escape(citation["locator"])) in evidence


def test_record_prose_links_references_and_sibling_records():
    html = page("curated/ATTEMPTAttentionalMixturesOfSoftPrompts.html")
    notes = between(html, '<div class="identity-box">', "</div>")
    assert ("https://arxiv.org/abs/2205.11961", "arXiv:2205.11961") in Links(notes).anchors
    html = page("curated/AcceleratedGradientAndNegativeCurvatureExploitationForNonConvexOptimization.html")
    notes = between(html, '<div class="identity-box">', "</div>")
    target = "AIMech:PerturbedGradientDescentForEscapingSaddlePointsInHessianLipschitzOptimization"
    assert (CURATED / f"{target.split(':')[1]}.yaml").is_file()
    assert (f"../curated/{target.split(':')[1]}.html", target) in Links(notes).anchors


CLEAR_REFERENCE = re.compile(r"\barXiv:[0-9]{4}\.[0-9]{4,5}|\bdoi:10\.[0-9]{4,9}/|https?://", re.I)


def test_no_curated_record_content_shows_an_unlinked_reference():
    """Every arXiv:ID, doi:10.x/... and URL in curated record content is a link."""
    unlinked = {}
    for path in sorted((PAGES / "curated").glob("*.html")):
        html = path.read_text(encoding="utf-8")
        content = between(html, '<div class="detail-header">', "<!-- Ontology & Grounding Neighborhood Diagram -->")
        text = re.sub(r"<a\b[^>]*>.*?</a>", " ", content, flags=re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        if found := CLEAR_REFERENCE.findall(text):
            unlinked[path.name] = found
    assert unlinked == {}


# ------------------------------------------------------------- term links --

def test_examined_aio_candidates_show_their_labels():
    names = {record(p)["id"]: record(p)["name"] for p in AIO.glob("*.yaml")}
    checked = 0
    for path in sorted(CURATED.glob("*.yaml")):
        doc = record(path)
        if not doc.get("aio_no_match"):
            continue
        table = between(page(f"curated/{path.stem}.html"), 'aria-label="Examined AIO candidates"', "</table>")
        for target in doc["aio_no_match"]["examined_targets"]:
            if target["target"] in names:
                cell = between(table, f"<code>{target['target']}</code>", "</td>")
                assert str(escape(names[target["target"]])) in cell, (path.stem, target["target"])
                checked += 1
    assert checked > 1000


def test_aio_predicates_subsets_and_owl_parents_link_resolvers():
    html = page("aio/AutoEncoderNetwork.html")
    relations = between(html, "Axiomatic Relationships", "</ul>")
    assert "has part</strong>" in relations
    assert ("http://purl.obolibrary.org/obo/BFO_0000051", "BFO:0000051") in Links(relations).anchors
    subsets = between(html, "<strong>Subsets:</strong>", "</ul>")
    for subset in record(AIO / "AutoEncoderNetwork.yaml")["subsets"]:
        assert (subset, subset) in Links(subsets).anchors
    parents = between(page("aio/Bias.html"), "Parent Classes", "</ul>")
    assert ("http://www.w3.org/2002/07/owl#Thing", "owl:Thing") in Links(parents).anchors


def test_predicate_labels_are_the_schema_definitions():
    schema = yaml.safe_load((ROOT / "src/aimech/schema/aimech.yaml").read_text(encoding="utf-8"))
    values = schema["enums"]["RelationshipPredicate"]["permissible_values"]
    assert set(render_pages.PREDICATE_LABELS) == set(values)
    for predicate, label in render_pages.PREDICATE_LABELS.items():
        assert values[predicate]["description"].startswith(label + ";")
