Public reconstructibility of suicide-related outcomes in 28 trial populations of liraglutide, semaglutide, and tirzepatide
Therapeutic Innovation & Regulatory Science
Vitor Motta Cabello dos Santos and Guilherme Keltke Santos Felippe
Independent researchers, Campinas, São Paulo, Brazil
Corresponding author: Vitor Motta Cabello dos Santos (cabellovitor@gmail.com)

Online Resource 2. Reproducibility data and analysis code

This December 9, 2026 resource adds a targeted source check to the December 8 audit of 28 trial populations. The underlying study edition identifier is JPH28-20261208-STEP11-WEEK49-CONSENSUS. Earlier editions and the documents supplied to the reviewers are preserved inside the history directory. Reviewer identifiers R1 and R2 denote Vitor Motta Cabello dos Santos and Guilherme Keltke Santos Felippe, respectively. Study records and earlier review materials retain their original identifiers.

Reproduce the results

Run python -B reproduce.py --check in the extracted directory with Python 3.11 or newer. The check authenticates the files, reconstructs the final record from both returned assessments and their consensus, verifies the preceding edition, and independently reconstructs the 516 aggregate rows from the current coded positions. No external packages or network connection are needed.

Week-49 vital status in STEP 11
The two authors agreed that evidence of complete ascertainment through week 49 is indeterminate. Their decision covers the strict follow-up analysis for CJ28-8aa5c2846c18f8344f0a. Under the protocol, some participants could complete the trial before week 49. Six people on semaglutide and two on placebo stopped treatment early; the examined sources do not establish how many received a week-49 contact or equivalent follow-up. During the observed period the source reported zero all-cause deaths among 101 semaglutide and 49 placebo participants.
The historical-treated unions remain 14/28 populations for recorded ideation, 13/28 for attempts coded as adverse events and 22/28 for death. Under the strict rule, documentation through the planned end is confirmed for 0/28 populations for each outcome. All 65 candidate method-specific positions remain indeterminate under this restriction.

Locate the evidence and decisions
source_review/step11_ratification/ contains de-identified copies of the two final individual returns and their consensus. Each refers to the exact evidence dossier as issued and the hashes of the original unredacted returns. The disclosure of the proposed interpretation preceded this author assessment. Earlier agreement statistics refer to their original comparisons.
source_review/followup_and_scales/step11.json is the current ratified evidence summary. It identifies the protocol, clinical study report synopsis, analysis plan, registry, primary article and appendix.
followup/END_WINDOW_ASSESSMENT.json gives the 65 method-specific assessments. followup/END_WINDOW_BEFORE_AFTER.html is their readable index, and followup/FROZEN_FOLLOWUP_RULES.txt gives the rule applied.
results/targeted_revision_impact.json identifies the strict decision and the historical changes in source notes for STEP 11 and SURMOUNT-J.
results/current_position_ledger.json records the 784 applicable primary classifications and 224 structurally inapplicable positions. results/current_documentary_results.json contains the primary modality and union counts and the other sensitivity scenarios. Their numerical inputs and outputs were preserved from the preceding edition.
source_review/followup_and_scales/surmount.json supplies the C-SSRS results for 224 SURMOUNT-J respondents and compares ideation with attempt across matched SURMOUNT-1 windows. source_review/ratification/ preserves the earlier author decisions on the four SURMOUNT trial groups and safety window. source_review/tran/ compares Tran et al. with the trial corpus. reextraction/ preserves the earlier 19-position exercise and its original comparator.

History and integrity
history/step11_technical_20261208.zip is the complete archive supplied for this STEP 11 decision. Its pre-ratification status and nested prior editions are historical. The original evidence file whose hash is cited in the returns is source_review/followup_and_scales/step11.json inside that archive. Earlier scripts referring to the three older archives can be run from that historical directory tree. MANIFEST.json records the size and SHA-256 of every other file in this edition.

Interpreting the recorded counts
See Online Resource 1, Table S23. The historical treated counts describe recorded observation. The corresponding fractions with zero in every arm among reconstructed populations are 10/14, 10/13 and 22/22. Mortality records support 20 of the 22 death reconstructions. SURMOUNT-1 and SURMOUNT-2 rely on adverse-event reports alone. For source-defined safety, matching the SURMOUNT-1 initial window for both outcomes yields 15/28 for ideation and 14/28 for attempt. The separate extension subgroup through week 193 remains indeterminate for both all-severity terms by original arm. The historical paired agreement (November) and third-reviewer re-extraction (19 positions against December 2) predate the December 8 changes. None of those 19 IDs overlaps the 15 author-revised IDs. The third reviewer matched all 15 classifications and all 44 position-specific arm counts in the subsequent targeted check. The code and counts describe the current frozen decisions.
In the extracted root, run: python -B analysis/reproduce_editorial_counts.py --root . --check results/reporting_scope.json

Third-reviewer check confirmed by the author on December 9, 2026

The author confirmed that the third reviewer completed the 15 re-extractions without knowing the earlier answers. The export retained a draft label, blank reviewer and independence fields, and no closure time. A preparation note mentions exposure to proposals and the tool-use field allows tools or proposed answers. The records alone cannot establish masking or the scope of assistance. See reextraction_15/provenance.json for the dated clarification and the original file hashes. The scientific results and previous agreement estimates remain those of their respective dated analyses.

The main check also runs reextraction_15/verify.py. The summary in reextraction_15/comparison.json reports 15/15 classification matches, 44/44 matching arm pairs, zero overlap with the earlier 19 and identical outcome totals after substituting the re-extracted values. See reextraction_15/README.txt for the comparison rules.
