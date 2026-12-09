# Public reconstruction of suicide-related trial outcomes

**[Download ESM 2 · v2.2.0](https://github.com/vmcabello/incretin-suicide-reporting-audit/releases/download/v2.2.0/ESM_2.zip)** · [Browse the data and code](tirs28/) · [Release notes](https://github.com/vmcabello/incretin-suicide-reporting-audit/releases/tag/v2.2.0)

This is the exact Online Resource 2 submitted to *Therapeutic Innovation & Regulatory Science* on 9 December 2026 for *Public reconstructibility of suicide-related outcomes in 28 trial populations of liraglutide, semaglutide, and tirzepatide*. The release contains the data and code only. The journal name identifies the submission and implies no editorial decision.

## What the audit measures

The audit asks whether public sources provide enough information to reconstruct the number of people with a recorded outcome in each original randomized arm. It covers 28 selected populations from 27 trial registrations. Four definitions of population and follow-up are evaluated separately. The audit concerns reporting and does not estimate clinical risk.

Of 784 applicable positions, 8 were directly reconstructible, 241 required derivation, 129 were incomplete in the examined sources and 406 were unknown. An additional 224 combinations were structurally inapplicable.

### Historical treated population

| Recorded outcome | Populations with arm counts | Of these, zero recorded in every arm | Populations with documented ascertainment for everyone through the planned end |
|---|---:|---:|---:|
| Suicidal ideation | 14/28 | 10/14 | 0/28 |
| Suicide attempt | 13/28 | 10/13 | 0/28 |
| Death by suicide | 22/28 | 22/22 | 0/28 |

These secondary summaries count each population once across methods. Adverse-event reports supported the ideation and attempt counts. Mortality records supported 20 death reconstructions. Two relied on adverse-event reports alone. All 22 required derivation. A recorded zero leaves uncertainty about unobserved follow-up.

## Reproduce the submitted results

Use Python 3.11 or later with the standard library. Extract the [original ZIP](https://github.com/vmcabello/incretin-suicide-reporting-audit/releases/download/v2.2.0/ESM_2.zip) into an empty folder and run these commands there. In a repository checkout, first change into `tirs28/`.

```console
python -B reproduce.py --check
python -B analysis/reproduce_editorial_counts.py --root . --check results/reporting_scope.json
```

Keep extra files outside that folder. The first command checks the manifest, prior editions, 784 applicable positions, 516 aggregate rows and the targeted 15-position re-extraction. The second verifies the counts in the summary above. To replay the historical analyses as well, run `python -B reproduce.py --check` from the repository root.

**SHA-256 of the release asset `ESM_2.zip`**

`79a4e5a149bbc41cd9692c4448bbde91e8bfceea532caad7a09485c32e8d7b7d`

GitHub's automatic source archives contain the entire repository. Only the attached `ESM_2.zip` matches the submitted archive.

## Find the evidence

| Question | Files |
|---|---|
| Which populations and sources were examined? | [Population list](tirs28/data/frozen_trial_populations.json) · [Source catalog](tirs28/evidence/review_source_catalog.json) |
| How was each position classified? | [Data dictionary](DATA_DICTIONARY.md) · [Ledger](tirs28/results/current_position_ledger.json) · [Unknowns](tirs28/results/current_unknown_reasons.json) |
| How do methods and follow-up affect the counts? | [Primary and sensitivity tables](tirs28/results/current_documentary_results.json) · [Reporting scope](tirs28/results/reporting_scope.json) · [Follow-up](tirs28/followup/END_WINDOW_ASSESSMENT.json) |
| Which judgments changed? | [Rule amendments](tirs28/data/rule_amendments.json) · [SURMOUNT](tirs28/source_review/ratification/consensus.json) · [STEP 11](tirs28/source_review/step11_ratification/consensus.json) |
| What did the reviewers check? | [November agreement](tirs28/results/pre_consensus_agreement.json) · [Procedural clarification](tirs28/data/pre_consensus_procedure_clarification.json) · [19 earlier positions](tirs28/reextraction/comparison.json) · [15 revised positions](tirs28/reextraction_15/comparison.json) · [Provenance](tirs28/reextraction_15/provenance.json) |

The two study reviewers reported recording their November ratings separately before seeing each other's answers. They agreed on 720/784 classifications (Cohen’s κ = 0.865). That statistic predates the December updates. The later source check matched all 15 revised classifications and all 44 position–arm numerator/denominator pairs. Those 15 positions were distinct from the earlier 19.

## Versions and licenses

The [status index](CURRENT_STATUS_INDEX.json) and [release metadata](RELEASE_METADATA.json) identify the current resource. Earlier identifiers inside the [submitted files](tirs28/README.txt) trace the December 8 decisions and their predecessors.

- [v2.1.0](https://github.com/vmcabello/incretin-suicide-reporting-audit/releases/tag/v2.1.0) preserves the November consensus in `consensus784/`.
- [v2.0.0](https://github.com/vmcabello/incretin-suicide-reporting-audit/releases/tag/v2.0.0) preserves the first 28-population analysis in `core28/`.
- [v1.6.1](https://github.com/vmcabello/incretin-suicide-reporting-audit/releases/tag/v1.6.1) covers the separate 182/159-unit historical corpus.

The authors’ software uses the [MIT license](tirs28/LICENSE). Their classifications and documentation use [CC BY 4.0](tirs28/DATA_LICENSE.md). Third-party rights remain with their owners.
