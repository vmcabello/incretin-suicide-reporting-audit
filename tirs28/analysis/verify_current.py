"""Independently check the aggregate tables, safety-window alternative and Tran Figure 1.

Usage: python verify_current.py <unpacked-ESM2-directory>
Uses only the standard library and does not modify the package or import its analysis.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO


REFS = ('REF_HISTORICAL_TREATED', 'REF_ITT', 'REF_SAFETY_SOURCE', 'REF_ON_TREATMENT')
OUTCOMES = ('suicidal_ideation', 'suicide_attempt', 'suicide_death')
AE, SCALE, MORT = ('adverse_event_reports', 'suicidality_specific_structured_assessment',
                   'all_cause_mortality_derivation')
UNION = 'secondary_any_modality'
# Among applicable cells, max implements OR across modalities and min implements
# AND across populations. This ordering also distinguishes direct and derived proof.
NA, INCOMPLETE, UNKNOWN, DERIVED, DIRECT = range(5)
CODES = dict(not_applicable=NA, bounded_not_complete=INCOMPLETE,
             unknown=UNKNOWN, complete_derived=DERIVED, complete_direct=DIRECT)
SAFETY = ('REF_SAFETY_SOURCE', 'suicidal_ideation')
S1 = 'NCT04184622:CANDIDATE_BLOCK'

# Source figure transcription: registry, active/placebo persons, active/placebo person-years.
FIGURE = {
    'NN8022-1839-main': ('NCT01272219', 3, 0, 4625, 2125),
    'NN8022-3970': ('NCT01557166', 1, 0, 98, 105),
    'NN9536-4373': ('NCT03548935', 5, 3, 1852, 915),
    'NN9536-4374': ('NCT03552757', 2, 0, 1139, 566),
    'NN9536-4576': ('NCT04074161', 1, 0, 356, 121),
    'I8F-MC-GPHK': ('NCT04184622', 2, 1, 2625, 852),
    'I8F-MC-GPHM': ('NCT04657016', 1, 0, 412, 394),
}


def check(ok, issue):
    if not ok:
        raise ValueError(str(issue))


def read(base, name):
    return json.loads((base / name).read_bytes())


def unique(items, key):
    result = {}
    for item in items:
        k = key(item)
        check(k not in result, ('duplicate key', k))
        result[k] = item
    return result


def position_key(r):
    return (r['unit_id'], r['reference_id'], r['component'], r['modality'])


def aggregate_key(r):
    return (r['scenario_id'], r['reference_id'], r['component'], r['modality'])


def selected_populations(scenario, populations):
    if scenario.startswith('PROGRAM_'):
        return [u for u, r in populations.items() if r['program'] == scenario[8:]]
    if scenario.startswith('LEAVE_OUT_'):
        return [u for u, r in populations.items() if r['program'] != scenario[10:]]
    if scenario == 'WITHOUT_FOUR_MEMBERSHIP_AMENDMENTS':
        return [u for u, r in populations.items() if not r.get('membership_amendment')]
    return list(populations)


def cell_states(ledger, populations, selected, ref, outcome, requested, modalities, scenario, withhold=False):
    groups = defaultdict(list)
    for u in selected:
        mods = modalities if requested == UNION else (requested,)
        cells = [ledger[u, ref, outcome, m] for m in mods]
        value = max(UNKNOWN if withhold and c == DERIVED else c for c in cells)
        target_id = populations[u]['registry_id'] if scenario == 'REGISTRY27_ALL_POPULATIONS' else u
        group = groups[target_id]
        if value != NA:
            group.append(value)
    return {target_id: min(values, default=NA) for target_id, values in groups.items()}


def check_aggregate(row, states, before_withholding):
    counts = Counter(states.values())
    n = len(states) - counts[NA]
    complete = counts[DIRECT] + counts[DERIVED]
    upper = complete + counts[UNKNOWN]
    expected = {
        'N': n, 'complete': complete, 'complete_direct_supported': counts[DIRECT],
        'complete_requires_derivation': counts[DERIVED], 'unknown': counts[UNKNOWN],
        'not_applicable': counts[NA], 'bounded_not_complete': counts[INCOMPLETE],
        'lower_numerator': complete if n else None, 'upper_numerator': upper if n else None,
        'identification_lower': complete / n if n else None,
        'identification_upper': upper / n if n else None,
        'interval_type': 'conditional_identification_not_confidence' if n else 'not_applicable',
        'denominator_unit': ('registry_all_populations' if row['scenario_id'] == 'REGISTRY27_ALL_POPULATIONS'
                             else 'randomized_population'),
        'analysis_level': 'union_secondary' if row['modality'] == UNION else 'modality_primary',
        'unknown_introduced_by_proof_withholding': sum(
            value == UNKNOWN and before_withholding[u] >= DERIVED for u, value in states.items()),
    }
    for field, value in expected.items():
        check(row[field] == value, (aggregate_key(row), field, row[field], value))
    for field, codes in [('complete_ids', (DIRECT, DERIVED)), ('direct_supported_ids', (DIRECT,)),
                         ('derived_required_ids', (DERIVED,)), ('unknown_ids', (UNKNOWN,)),
                         ('bounded_not_complete_ids', (INCOMPLETE,))]:
        ids = sorted(u for u, value in states.items() if value in codes)
        check(ids == sorted(row[field]), (aggregate_key(row), field))


def verify_aggregates(data, ledger, populations):
    rows = unique(data['primary_modality_tables'] + data['secondary_union_tables'] +
                  data['sensitivity_tables'], aggregate_key)
    scenarios = ['FULL28', 'REGISTRY27_ALL_POPULATIONS', 'WITHOUT_FOUR_MEMBERSHIP_AMENDMENTS',
                 'WITHHOLD_DERIVED_PROOFS', 'NO_MORTALITY_MODALITY']
    scenarios += [prefix + name for prefix in ('PROGRAM_', 'LEAVE_OUT_')
                  for name in ('STEP', 'SCALE', 'SURMOUNT')]
    expected_keys = set()
    for scenario in scenarios:
        selected = selected_populations(scenario, populations)
        modalities = (AE, SCALE) if scenario == 'NO_MORTALITY_MODALITY' else (AE, SCALE, MORT)
        for ref, outcome, mod in product(REFS, OUTCOMES, (*modalities, UNION)):
            key = (scenario, ref, outcome, mod)
            expected_keys.add(key)
            args = ledger, populations, selected, ref, outcome, mod, modalities, scenario
            baseline = cell_states(*args)
            observed = cell_states(*args, withhold=True) if scenario == 'WITHHOLD_DERIVED_PROOFS' else baseline
            check_aggregate(rows[key], observed, baseline)
    check(len(expected_keys) == 516 and expected_keys == set(rows), 'aggregate table key coverage')
    return rows


def verify_window(ledger, populations, aggregate, published):
    key = (S1, *SAFETY, AE)
    check(ledger[key] == UNKNOWN, 'frozen SURMOUNT-1 safety window must remain unresolved')
    alternate = dict(ledger)
    alternate[key] = DERIVED
    summary = unique(published['union_comparison'], lambda r: (r['reference_id'], r['component']))
    check(set(summary) == set(product(REFS, OUTCOMES)), 'published window comparison row coverage')
    check(published['judgment_id'] == 'CJ28-facbf2ea84824ff55c4f', 'window target identity')
    expected_arms = {'Placebo': (1, 643), '5 mg Tirzepatide': (0, 630),
                     '10 mg Tirzepatide': (0, 636), '15 mg Tirzepatide': (0, 630)}
    arms = unique(published['initial_window_arm_facts'], lambda r: r['arm'])
    check({name: (r['n'], r['N']) for name, r in arms.items()} == expected_arms,
          'alternative initial-window arms')
    totals = Counter(alternate.values())
    check(published['initial_window_position_totals'] == {name: totals[c] for name, c in CODES.items()},
          'published alternative position totals')
    changes = {}
    for ref, outcome in product(REFS, OUTCOMES):
        args = populations, list(populations), ref, outcome, UNION, (AE, SCALE, MORT), 'FULL28'
        old = cell_states(ledger, *args)
        new = cell_states(alternate, *args)
        for label, states in [('frozen', old), ('initial_window', new)]:
            counts = Counter(states.values())
            expected = {'complete': counts[DIRECT] + counts[DERIVED], 'unknown': counts[UNKNOWN]}
            check(summary[ref, outcome][label] == expected, (ref, outcome, label, 'window comparison'))
        different = {u for u in old if old[u] != new[u]}
        if different:
            changes[ref, outcome] = different
    check(changes == {SAFETY: {S1}}, 'alternative changed an unintended main union')
    old = aggregate[('FULL28', *SAFETY, UNION)]
    relevant = cell_states(alternate, populations, list(populations), *SAFETY, UNION,
                           (AE, SCALE, MORT), 'FULL28')
    counts = Counter(relevant.values())
    new_complete = counts[DIRECT] + counts[DERIVED]
    check(counts[UNKNOWN] == old['unknown'] - 1 and new_complete == old['complete'] + 1 and
          counts[DIRECT] == old['complete_direct_supported'] and
          counts[DERIVED] == old['complete_requires_derivation'] + 1, 'week-76 sensitivity totals')
    return dict(frozen=[old['complete'], old['unknown']],
                initial_76_weeks=[new_complete, counts[UNKNOWN]], denominator=old['N'])


def verify_tran(base, populations):
    data = read(base, 'source_review/tran/tran_crosswalk.json')
    with ZipFile(base / 'history/step11_technical_20261208.zip') as technical:
        archive = technical.read('history/preceding_esm2.zip')
    check(sha256(archive).hexdigest() == data['audit_input_sha256'], 'crosswalk frozen input')
    with ZipFile(BytesIO(archive)) as z:
        initial = json.loads(z.read('results/current_position_ledger.json'))['records']
    baseline = {position_key(r): (r['judgment_id'], r['source_scoped_status']) for r in initial
                if r['source_scoped_status'] != 'not_applicable'}
    records = unique(data['records'], lambda r: r['unit_id'])
    check(records.keys() == populations.keys(), 'crosswalk population coverage')
    found = {}
    frozen = {}
    for u, record in records.items():
        check(record['registry_id'] == populations[u]['registry_id'], (u, 'registry ID'))
        check(record['original_arm_component_updates_from_Tran_alone'] == [], (u, 'standalone promotion'))
        fig = record['figure1_data']
        if fig is None:
            check(record['figure1_study_id'] is None and
                  record['membership_in_91_from_publication'] == 'not_established', (u, 'unlisted trial'))
        else:
            active, placebo = [fig[key + '_by_treatment_received'] for key in ('active', 'placebo')]
            check(active['participant_denominator'] is None and placebo['participant_denominator'] is None,
                  (u, 'person-time assigned as participant denominator'))
            check(record['membership_in_91_from_publication'] == 'demonstrated_by_Fig1', (u, 'Fig. 1'))
            key = record['figure1_study_id']
            check(key not in found, (key, 'duplicate shown trial'))
            found[key] = (record['registry_id'], active['people_with_composite'], placebo['people_with_composite'],
                          active['person_years'], placebo['person_years'])
        for ref, outcomes in record['frozen_positions_by_reference'].items():
            for outcome, modalities in outcomes.items():
                for mod, r in modalities.items():
                    frozen[u, ref, outcome, mod] = (r['position'], r['frozen_status'])
    check(found == FIGURE, 'figure row identity, composite counts or person-time')
    check(frozen == baseline and len(frozen) == 784, 'frozen crosswalk source state or identity')
    check(data['summary']['not_named_in_figure'] == 21 and
          data['summary']['public_per_trial_subtype_rows_in_supplement'] == 0 and
          data['summary']['source_alone_changes_to_frozen_classifications'] == 0,
          'crosswalk limitations differ from source reading')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    base = parser.parse_args().package
    pop = unique(read(base, 'data/frozen_trial_populations.json')['records'], lambda r: r['unit_id'])
    source = read(base, 'results/current_position_ledger.json')['records']
    keyed = unique(source, position_key)
    ledger = {k: CODES[r['source_scoped_status']] for k, r in keyed.items()}
    check(len(pop) == 28 and len(ledger) == 1008 and sum(c != NA for c in ledger.values()) == 784,
          'source dimensions')
    rows = verify_aggregates(read(base, 'results/current_documentary_results.json'), ledger, pop)
    sensitivity = verify_window(ledger, pop, rows, read(base, 'results/surmount1_safety_window.json'))
    verify_tran(base, pop)
    print(json.dumps(dict(verified_aggregates=len(rows), week_76_safety_complete_unknown=sensitivity,
                          tran_populations=28, named_figure_trials=7, compared_frozen_positions=784)))


if __name__ == '__main__':
    main()
