# Public reconstruction of suicide-related trial outcomes

**Current release v2.1.0.** Code and data from the 26 November 2026 ESM 2 for **28 randomized populations in 27 trial registrations**, including the consensus for all **784 applicable positions**.

- [Download ESM 2](https://github.com/vmcabello/incretin-suicide-reporting-audit/releases/download/v2.1.0/ESM_2.zip) or open the [versioned release](https://github.com/vmcabello/incretin-suicide-reporting-audit/releases/tag/v2.1.0).
- [Consensus and pre-consensus ratings](consensus784/data/author_consensus.json), [position-level decisions](consensus784/results/current_position_ledger.json), [source catalog](consensus784/evidence/review_source_catalog.json), and [results with sensitivity analyses](consensus784/results/current_documentary_results.json).
- [Pre-consensus agreement](consensus784/results/pre_consensus_agreement.json), [changes from the preceding analysis](consensus784/results/consensus_impact.json), and [reviewer clarification](consensus784/data/r1_provenance_correction.json).
- [Status index](CURRENT_STATUS_INDEX.json) and [release metadata and archive hash](RELEASE_METADATA.json).

## Reproduce

Use Python 3.10 or newer with the standard library.

```console
python consensus784/reproduce.py --check
```

This verifies the ESM 2 manifest, reproduces five result files byte for byte, independently checks 516 aggregate rows, and runs 28 synthetic tests. It also reproduces the archived 227-position and R2 analyses. From the extracted release ZIP, run `python reproduce.py --check`. From the repository root, the same command checks the current package and the previous public analyses.

## Scope

The audit records 16 directly complete positions, 224 complete with derivation, 129 incomplete within the bounded source scope, and 415 unknown. An additional 224 positions are structurally inapplicable. The pre-consensus assessments agreed on 720 of 784 classifications (nominal κ = 0.865). Both reviewers reported no prior exposure to proposed classifications for this round. The timing of the first reviewer's assessment relative to seeing the second reviewer's assessment remains unconfirmed.

Modality-specific results are primary. Secondary summaries count each population once across applicable modalities. For historically treated participants, these summaries identify 10 of 28 populations with reconstructible ideation results, 12 with reconstructible attempt results, and 22 with reconstructible death results. All 22 death reconstructions in this summary require derivation. The unit of analysis is documentary reconstructibility within the enumerated populations.

## Earlier versions

- [v2.1.0](https://github.com/vmcabello/incretin-suicide-reporting-audit/releases/tag/v2.1.0) contains the full consensus from ESM 2.
- [v2.0.0](https://github.com/vmcabello/incretin-suicide-reporting-audit/releases/tag/v2.0.0) preserves the original public 28-population analysis in `core28/`.
- [v1.6.1](https://github.com/vmcabello/incretin-suicide-reporting-audit/releases/tag/v1.6.1) preserves results for the earlier 182/159-unit historical corpus.

## Licenses

Author-owned software uses the MIT license. Author-owned classifications and documentation use CC BY 4.0. Third-party rights remain with their owners. This is a data and code release.
