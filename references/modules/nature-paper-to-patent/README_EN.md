# `nature-paper-to-patent` Skill

[中文说明](README.md)

`nature-paper-to-patent` converts papers, theses, technical reports, source code, figures, or inventor notes into evidence-constrained Chinese invention patent drafts. It also supports patent-point mining and attorney-facing Chinese technical disclosure drafts from project documents and code.

## What To Use It For

- Identify patentable technical contributions from papers or technical materials.
- Scan project documents, code, Word, and PowerPoint files to mine patent points and merge them into a Chinese technical disclosure.
- Run prior-art comparison with a CNIPA published-patent search path and public verification links.
- Generate technical disclosure `.md` and `.docx` files with Mermaid system/process diagrams.
- Revise an existing disclosure by merging new material, correcting facts, or adjusting protection focus while preserving timestamped versions and revision logs.
- Build source IDs and an evidence ledger before drafting claims.
- Route algorithm, device, system, process, material, or hybrid inventions to the right drafting rules.
- Generate claims, specification, abstract, abstract drawing, and full review draft.
- Check whether every claim feature can be traced back to source evidence.

## What You Need To Provide

- Paper PDF, technical report, code, figures, experiment records, or inventor notes.
- Protection target: method, system, device, material, process, or software workflow.
- Known prior art, confidential information, and terms that must be preserved.

## Outputs

- Technical problem, technical solution, implementation chain, and beneficial-effect analysis.
- Technical disclosure Markdown / Word with prior-art discussion, system diagram, process flowchart, and consistency QA.
- Claim draft with evidence mapping for each feature.
- Specification, abstract, drawing description, and black-and-white flowchart.
- Optional DOCX, SVG, PNG, and review report.

## Runtime and Dependencies

- Full functionality depends on the skill directory's `manifest.yaml`, `static/`, `references/`, `scripts/`, and `requirements.txt`.
- DOCX, formula, or flowchart generation uses local Python dependencies and scripts.
- Disclosure-specific Office conversion, Mermaid rendering, CNIPA search, and revision-log scripts live under `scripts/disclosure/`; optional CNIPA dependencies are in `scripts/disclosure/requirements-cnipa.txt`.

## Boundaries

- This is technical drafting support, not a replacement for a patent attorney or legal opinion.
- The skill does not invent embodiments, experimental data, claim features, or prior-art comparisons.
- Features without evidence are marked as gaps rather than written into the independent claim.

## Related Skills

- `nature-reader`: turn the paper into traceable reading material first.
- `nature-writing`: extract contribution and technical narrative.
- `nature-figure`: draft patent flowcharts or structural schematics.
