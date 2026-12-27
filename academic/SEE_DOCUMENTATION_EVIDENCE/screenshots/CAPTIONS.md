# Figure captions and coverage

Files 01–06 depict an earlier scripted revenue workflow. Image 07 shows Docker unavailable at that time. Files 08–15 are the later browser7 captures of the repository QA session. Use the top software panel of 13 for the repair study. Its lower panels concern separate experiments. Source files and hashes are in 17.

| Original capture, renamed | Suggested caption | Pixels | Chapter | Slide |
|---|---|---|---|---|
| [01-command-centre.png](01-command-centre.png) | Command Centre with completed revenue scenario | 1440 × 1301 | M5 / I1 | M2 / I2 |
| [02-agent-world.png](02-agent-world.png) | Agent World roles and playback timeline | 1440 × 900 | M3 / I1 | M5 / I4 |
| [03-verifier-revenue-mismatch.png](03-verifier-revenue-mismatch.png) | Verifier rejects a revenue discrepancy in replay | 1440 × 900 | M6 / I3 | M8 / I6 |
| [04-selective-replanning.png](04-selective-replanning.png) | Plan v2 preserves inspection and revises aggregation | 1440 × 1118 | M4,7 / I3 | M6,9 / I6 |
| [05-memory-explorer.png](05-memory-explorer.png) | Memory categories, provenance and verified records | 1440 × 1439 | M3,7 / I2 | M5 / I5 |
| [06-checkpoint-history.png](06-checkpoint-history.png) | Recovery Centre with checkpoints and journal | 1440 × 1541 | M3,6 / I3 | M8 / I6 |
| [07-earlier-docker-unavailable.png](07-earlier-docker-unavailable.png) | Historical diagnostics with Docker unavailable | 1440 × 1162 | M5,6 / I3 | M8 / I6 |
| [08-issue-intake.png](08-issue-intake.png) | Repository Studio, approved discount issue and pinned image | 1440 × 1451 | M5 / I1 | M4,7 / I3 |
| [09-imports.png](09-imports.png) | Static import relationships across source and tests | 1440 × 1179 | M3,4 / I2 | M6 / I5 |
| [10-verified-discount-diff.png](10-verified-discount-diff.png) | One-line discount repair with seven container checks | 1440 × 1175 | M5,7 / I5 | M7,9 / I7 |
| [11-verification-and-pytest.png](11-verification-and-pytest.png) | Contract, hash evidence and expanded baseline failure | 1366 × 1617 | M6,7 / I3 | M8,9 / I6 |
| [12-presentation-mode.png](12-presentation-mode.png) | Agent World in Present with completed snapshot and replay | 1440 × 1333 | M7 / I5 | M9 / I7 |
| [13-research-lab.png](13-research-lab.png) | Software issue rows above earlier experiment panels | 1440 × 2705 | M7 / I3 | M9 / I6 |
| [14-mobile-evidence.png](14-mobile-evidence.png) | Narrow viewport during evidence review | 390 × 2354 | M6 / I3 | M8 / I6 |
| [15-repository-studio-light.png](15-repository-studio-light.png) | Verified discount diff in light theme | 1440 × 1175 | M5 / I5 | M7 / I7 |

## Requested subjects

| Request | Evidence and gap |
|---|---|
| 1 dashboard · 2 world | 01 and 02, historical. 12 for the repository presentation. |
| 3 Studio · 4 dependencies · 5 intake | 08, 09, 15. Imports are displayed as labelled relationships. No separate node-link screenshot. 08 has previous results below the form. |
| 6 repair plan | Missing repository plan screenshot. Use the milestone events in heldout/transfer and diagram 02. 04 only illustrates revenue revision. |
| 7 live execution and terminal | 11 shows recorded pytest output inside the UI. No mid-run terminal capture verified. |
| 8 diff · 9 accepted verification | 10, 11 and 15. The red trace in 11 is the initial reproducer. |
| 10 incorrect patch rejection | Missing specific UI capture. Cite live/E-inventory/events.jsonl 52–54 or revision/shipping 52. 03 is a different domain. |
| 11 selective replan · 12 preserved progress | 04 shows both on scripted data. For a live repair use shipping events 56–59. No matching software screen. |
| 13 memory · 14 checkpoint and crash | 05 and 06. No process-crash screenshot. Use live-crash3/result.json and events 49–61. |
| 15 Docker status | 08 shows pinned image, 10–11 show actual checks. 07 is earlier unavailability. No current Docker Desktop screen. |
| 16 research · 17 faculty | 13 and 12. Use charts for paired totals. |
| 18 automated tests | 11 covers an individual public failure. Current suite terminal capture missing. Use final-check logs and freeze-ui. |
| 19 repository tree · 20 Git and implementation | Missing IDE, Git terminal and current code screenshots. Use architecture/source-index.csv, git-snapshot.txt and verbatim snippets. |

Older console-style PNGs in docs/review/ppt_evidence cannot establish native screen capture or final counts. They were excluded. Do not present substitutes as screenshots.
