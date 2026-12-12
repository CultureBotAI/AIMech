"""Record content visible on the AIMech concept and ontology class pages."""

PROFILE = {
    "version": 1,
    "features": [
        {"key": "aliases", "short": "Alt", "label": "Alternative names"},
        {"key": "sources", "short": "Src", "label": "Listed sources"},
        {"key": "mappings", "short": "Map", "label": "AIO–curated mappings"},
        {"key": "claims", "short": "Clm", "label": "Claims with cited evidence"},
    ],
}


def record_vector(record):
    """Evaluate the same enriched sections used to render a record's detail view."""
    aliases = "+" if record["aliases"] else "-"
    sources = "+" if record["sources_count"] else "-"
    if record["origin"] == "aio":
        # Reverse mappings are computed from the complete local curated catalogue.
        mappings = "+" if record["mapped_curated"] else "-"
        claims = "/"  # Imported ontology classes have no curated claims section.
    else:
        if record["aio_mappings"]:
            mappings = "+"
        elif record["aio_no_match"]:
            mappings = "-"
        else:
            mappings = "?"  # No assessment or no-match decision was supplied.
        source_ids = {source["source_id"] for source in record["evidence_sources"]}
        cited = any(
            evidence.get("source_id") in source_ids
            for claim in record["claims"]
            for evidence in claim.get("evidence", [])
        )
        claims = "+" if cited else "-"
    by_key = {"aliases": aliases, "sources": sources, "mappings": mappings, "claims": claims}
    return "".join(by_key[feature["key"]] for feature in PROFILE["features"])
