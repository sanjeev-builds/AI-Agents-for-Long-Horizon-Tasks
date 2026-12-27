# AAFLHT — Agent World
## Semester-end evaluation evidence · 26 December 2026

**Sanjeev Kumar · R23EA106 · AIML-B · REVA University**  
Individual Major Project · AI Agents for Long Horizon Tasks

The strongest defensible result is a working local repair workflow that can reject plausible mistakes and resume a published edit in one controlled failure window. The conventional loop verified 4/10 issues. AAFLHT verified 3/10 at higher token and time cost. Lead with both facts.

### Prepare the four submissions

| Deliverable | Start here | Transfer into the official master |
|---|---|---|
| Major Project Phase-1 report | [03 · Nine chapters](03_MAJOR_PROJECT_REPORT_CONTENT.md) | Expand Chapters 3–7 with 08–10, insert numbered figures and use 12 for references |
| Major Project presentation | [05 · Twelve core slides](05_MAJOR_PROJECT_PPT_CONTENT.md) | Keep optional five slides after the main sequence. Use cues as presenter notes |
| Internship report | [04 · Six chapters](04_INTERNSHIP_REPORT_CONTENT.md) | Complete the [editable self-assessment](architecture/proficiency.csv) and genuine reflection and records |
| Internship presentation | [06 · Eight core slides](06_INTERNSHIP_PPT_CONTENT.md) | Confirm ratings and dates. Up to three optional walkthroughs |

These are content drafts and evidence assets. The university templates, certificates, signatures and any applicable front matter must be confirmed before final Word, PDF or PowerPoint submission. [14 · Student input](14_STUDENT_INPUT_REQUIRED.md) is the outstanding record list.

### Evidence directory

- [01 · Identity](01_PROJECT_IDENTITY.md) distinguishes academic phases from engineering phases. [02 · Status](02_VERIFIED_PROJECT_STATUS.md) resolves earlier count and capability claims.
- [07 · Environment](07_TECHNOLOGY_STACK.md) and [08 · Implementation map](08_IMPLEMENTATION_REFERENCE_MAP.md) point to [source excerpts](code_snippets/implementation.md), [local Git](architecture/git-snapshot.txt), [requirements](architecture/FINAL_REQUIREMENT_TRACEABILITY.md) and [schema](architecture/sqlite-schema.sql).
- [09 · Testing](09_TEST_CASES_AND_BUG_LOG.md) includes 17 examples and eight fixes. [Readable test output](raw_results/test-log-extract.md) indexes the recorded selections. The original logs retain their encoding.
- [10 · Results](10_RESEARCH_RESULTS.md) separates the live pilot, corrected comparison, selected follow-up, live-edit restart and scripted studies. [11 · Phase II](11_PHASE_2_ACADEMIC_PLAN.md) is a proposed schedule.
- [12 · References](12_VERIFIED_REFERENCES.md) supports [the original draft](research_manuscript/RESEARCH_MANUSCRIPT_PHASE_III.md) and [paper brief](research_manuscript/RESEARCH_BRIEF.md). No verified publication is claimed.
- [13 · Rubric](13_EVALUATION_RUBRIC_MAPPING.md), [15 · Viva](15_VIVA_GUIDE.md) and [16 · Demo](16_LIVE_DEMO_SCRIPT.md) support preparation. Use the recorded demo route without services.
- [17 · Manifest](17_EVIDENCE_MANIFEST.csv) gives package-relative filenames, original sources, dates, evidence types, chapters, slides, limitations, hashes and byte counts. M means major project. I means internship. Source paths normally refer to the frozen checkout. Dates refer to records or local source metadata for archived items and preparation for new analysis. The index has one row per other file. It omits its own hash.

### Use the figures

The diagrams folder contains 12 designs. Insert SVG for scaling or PNG for compatibility. Both exports use a 3200 × 1920 canvas. Edit the matching MMD text in a Mermaid editor. Layout can reflow, especially for UML and DFD notation. The fixed SVG is also editable. The three figures in benchmark_charts share the [paired CSV](benchmark_charts/paired-trials.csv). Give the denominator and configuration in every results caption.

[15 genuine screenshots and subject register](screenshots/CAPTIONS.md) distinguishes seven earlier screens from eight later Chrome captures. Keep replay labels and the historical Docker warning visible. A figure, source listing or text log is a substitute evidence type only. Never caption one as a native screen capture.

### Verify the study offline

Extract the full folder before opening links. With Python 3.11 or later, run `python -B raw_results/audit.py` from the package directory. The script checks event hashes, matched case identities, token counts and totals, included replay IDs and revision trace hashes. It reads packaged files only. The original checkout's recalculation also checked candidate files and manifests. The ZIP deliberately omits full workspaces, databases, dependencies and runner images.

The main comparison has 20 observations. Add eight valid A–D observations for 28 included trials. Two invalid original C rows remain for transparency, giving 30 trial records on disk. Never add the transfer, interactive shipping recovery, crash runs or historical scripted trials to the primary denominator.

### Handling

The collected evidence is local. It includes the student's name, SRN and historical workstation paths in project logs. Review before wider distribution. No remote upload, commit or push was performed. The collection involved inspection, arithmetic, documentation and figure preparation only. No product modifications, fresh inference or new engineering trials were made.
