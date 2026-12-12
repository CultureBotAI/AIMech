# Concept browser content filters

Open **Record content** in the main catalogue, a concept kind or an ontology branch. Each control filters the complete table on that page. The strip beneath a concept name shows the same features in the same order. Search, sorting and existing filters work with these selections. The URL retains the selection and the static strip is readable with JavaScript disabled.

If the browser cannot read the content filters or assess every indexed row, it reports that the selected results are unavailable. Clear the selection to continue with the catalogue search and sorting.

| Feature | Evidence on the detail page | Recorded | Not recorded | Not assessed | Inapplicable |
|---|---|---:|---:|---:|---:|
| Alternative names | Curated aliases or imported AIO synonyms | 1,466 | 466 | 0 | 0 |
| Listed sources | A curated evidence source or an AIO definition source | 1,854 | 78 | 0 | 0 |
| AIO–curated mappings | An asserted mapping on a curated concept, or its reverse link on an AIO class | 1,439 | 493 | 0 | 0 |
| Claims with cited evidence | A curated claim with a citation resolving to a source in that concept | 1,490 | 0 | 0 | 442 |

These counts describe all 1,932 records in the initial pilot, based on AIMech `7ea64992`. For a curated mapping, an explicit no-match assessment establishes **Not recorded**. Without either a mapping or a no-match assessment, the browser displays **Not assessed**. For an AIO class, the back-links are checked against all curated mappings. Curated claims are **Inapplicable** to imported AIO classes. A negative cell describes the contents of the published record.

The site generator uses the ordered profile in `src/aimech/content_facets.py`. Recount the source records with `python scripts/adhoc/check_concept_content_facets.py --counts-only`. Pass the catalogue URL to the same script to compare all row states to the source and exercise filters in Chrome.
