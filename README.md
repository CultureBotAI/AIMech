# AIMech

AIO-grounded imports and maintained, evidence-backed artificial intelligence
concept records. AIMech extends the Mech curation workflow to AI;
it is not a fork of the upstream ontology or a claim that ontology membership
demonstrates a model's performance, safety, or causal mechanism.

## Sources

- [Artificial Intelligence Ontology on GitHub](https://github.com/berkeleybop/artificial-intelligence-ontology)
- [AIO on BioPortal](https://bioportal.bioontology.org/ontologies/AIO)
- [AIO documentation](https://berkeleybop.org/artificial-intelligence-ontology/)
- Joachimiak et al., *The Artificial Intelligence Ontology: LLM-Assisted
  Construction of AI Concept Hierarchies*, Applied Ontology 19(4),
  [doi:10.1177/15705838241304103](https://doi.org/10.1177/15705838241304103).

The bootstrap pins AIO release `2026-07-22`, upstream commit
`397851c547d1c4d8f06ef184f63c1d40bc86937a`. It contains 442 named AIO
classes spanning Bias, Layer, Machine Learning Task, Mathematical Function,
Model, Network, Preprocessing, and Training Strategy. BioPortal's total may
include external classes; AIMech counts only class IRIs in the AIO namespace.

Every generated record is `NOT_REVIEWED`. This is a deterministic import of
terminology, not an independent scientific review. The paper supplies ontology
context, not blanket evidence for every imported claim. The retained source
snapshot preserves the complete original export; the projection is not an OWL
reasoner and does not replace that export.

Concepts absent from AIO can be curated under `data/curated/` with stable
`AIMech:` IDs, inspected primary evidence, claim-specific citations and explicit
AIO mappings or documented no-match assessments. These maintained records remain
`DRAFT`; scientific reviews are saved separately. See [curated concepts](docs/curated-concepts.md).

## Work Locally

```bash
uv sync --locked --extra dev
just check
just vendored-check                     # verify the public, immutable CLAW pin
uv run --locked aimech seed              # read-only preview
uv run --locked aimech seed --check      # verify byte-for-byte reproduction
uv run --locked aimech validate
uv run --locked aimech validate-curated
```

`just check` is the offline local and CI quality gate. CI additionally runs
`just vendored-check`, which compares shared artifacts with the public CLAW
revision in `scripts/.vendored_canon_ref`. No API keys or live research
providers are needed. `seed --write` creates missing files only; it refuses to
overwrite changed records or delete unexpected files. Source upgrades are
explicit, reviewed changes to the snapshot and manifest, not automatic pulls.

## Ownership

| Path | Purpose |
| --- | --- |
| `sources/aio/` | Pinned upstream JSON, checksum, citation, and license |
| `src/aimech/schema/aimech.yaml` | Native LinkML contract |
| `src/aimech/importer.py` | Deterministic source-to-record projection |
| `data/aio/*.yaml` | Generated per-concept records; do not hand-edit |
| `data/curated/*.yaml` | Maintained AIMech-native concepts, evidence and AIO mappings |
| `src/aimech/schema/curated_concept.yaml` | Native curated-record contract |
| `.claude/skills/` | Record/category review and repository workflows |
| `reviews/structured/` | Timestamped schema-validated review YAML and derived Markdown |
| `history/` | Append-only curation-session sidecars created when work occurs |

Review issues belong to the upstream concept, importer, or maintained native
record, according to ownership. See
[the review profile](docs/record-review-profile.md) and
[source policy](docs/sources.md). No website, benchmark evaluator, or live
model-execution capability is claimed by this bootstrap.

Use [$aimech-add-record](.claude/skills/aimech-add-record/SKILL.md) to resolve a
concept, search the web and literature, inspect abstracts and PDFs, check for
duplicates, and add an evidence-backed native record or restore a missing AIO
record. It also supports upstream-term/source-update proposals. The skill is exposed
through the repository's `.agents/skills` link.

## Licensing

New AIMech code is BSD-3-Clause. AIO source data and derived concept records
remain **CC-BY-4.0**, attributed to the AIO authors. See [LICENSE-DATA](LICENSE-DATA)
and the unchanged upstream files under `sources/aio/`. Shared CLAW artifacts
retain their own notices and are governed by the pinned upstream manifest.

## Pages size limits

The deployment workflow checks the staged directory before upload. Like the
upload action, it skips `.git` and `.github` at any depth and counts each
published file name and its uncompressed bytes, including the root redirect,
both `.nojekyll` files, the root 404 page and the complete record download.
It follows links within the site
and rejects broken links, loops and links that leave the site.
Main at `313f6e06e87a` staged
1,973 files and 61,851,667 bytes. The limits allow at least 25% growth,
rounded up to 2,500 files and 80,000,000 bytes. That leaves 527 files and
18,148,333 bytes above that baseline. Review site growth before raising either
limit in `scripts/check_pages_budget.py`.

To reproduce the deployment check locally from the repository root, run

```bash
(
  set -eu
  site=$(mktemp -d)
  trap 'rm -r "$site"' EXIT
  cp index.html "$site/"
  cp -r pages "$site/"
  cp pages/404.html "$site/404.html"
  touch "$site/.nojekyll"
  uv run --locked python scripts/export_records.py --out "$site/pages/downloads" --commit "$(git rev-parse HEAD)"
  python3 scripts/check_pages_budget.py "$site"
  jq -es '.[0].records == (.[1] | length) or error("Download and catalogue record counts differ")' "$site/pages/downloads/manifest.json" "$site/pages/index.json"
)
```
