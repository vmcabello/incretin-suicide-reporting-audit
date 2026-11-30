"""Independent adjudication and table check starting from the approved 227-position flat labels."""
from collections import Counter
import io
import json
import zipfile

NA="not_applicable"
D="complete_direct"
R="complete_derived"
B="bounded_not_complete"
U="unknown"
UNION="secondary_any_modality"
MORT="all_cause_mortality_derivation"

def any_mod(labels):
    labels=set(labels)-{NA}
    if not labels:return NA
    for status in (D,R,U,B):
        if status in labels:return status
    raise AssertionError(labels)

def all_members(labels):
    labels=set(labels)-{NA}
    if not labels:return NA
    for status in (B,U,R,D):
        if status in labels:return status
    raise AssertionError(labels)

def check(root):
    read=lambda x:json.loads((root/x).read_bytes())
    votes=read('data/author_consensus.json')['answers']
    with zipfile.ZipFile(root/'history/consensus227_edition.zip') as z:
        old=json.loads(z.read('results/current_documentary_results.json'))['population_states']
        with zipfile.ZipFile(io.BytesIO(z.read('history/r2_review_edition.zip'))) as parent:
            roster=json.loads(parent.read('data/frozen_trial_populations.json'))['records']
    grid={};id_map={}; info={r['unit_id']:r for r in roster}
    for r in old:
        uid,ref,out,m=(r[k] for k in ('unit_id','reference_id','component','modality'))
        j,=r['judgment_ids']
        status=({"direct":D,"derived":R}[r["proof_kind"]] if r["state"]=="complete" else r["state"])
        new=votes[j]['choice'] if j in votes else status
        key=(uid,ref,out,m)
        assert key not in grid and j not in id_map
        grid[key]=new;id_map[j]=(status,new)
    assert len(grid)==1008 and len(votes)==784 and set(votes)=={k for k,(old,new) in id_map.items() if old!=NA}
    assert Counter(grid.values())=={D:16,R:224,B:129,U:415,NA:224}
    result=read('results/current_documentary_results.json')
    for line in result['population_states']:
        key=tuple(line[k] for k in ('unit_id','reference_id','component','modality'))
        v=grid[key]
        assert line['state']==('complete' if v in (D,R) else v)
        if v in (D,R):assert line['proof_kind']==('direct' if v==D else 'derived')
    all_mods={k[-1] for k in grid}
    rows=result['primary_modality_tables']+result['secondary_union_tables']+result['sensitivity_tables']
    for t in rows:
        sid,ref,out,mod=(t[k] for k in ('scenario_id','reference_id','component','modality'))
        units=set(info)
        if sid.startswith('LEAVE_OUT_'):units={u for u in units if info[u]['program']!=sid.removeprefix('LEAVE_OUT_')}
        if sid.startswith('PROGRAM_'):units={u for u in units if info[u]['program']==sid.removeprefix('PROGRAM_')}
        if sid=='WITHOUT_FOUR_MEMBERSHIP_AMENDMENTS':units={u for u in units if not info[u].get('membership_amendment')}
        mods=all_mods-{MORT} if sid=='NO_MORTALITY_MODALITY' else all_mods
        if mod!=UNION:
            assert mod in mods
            mods={mod}
        cells={};base={}
        for u in units:
            vals=[grid[u,ref,out,m] for m in mods]
            base[u]=any_mod(vals)
            if sid=='WITHHOLD_DERIVED_PROOFS':vals=[U if x==R else x for x in vals]
            cells[u]=any_mod(vals)
        if sid=='REGISTRY27_ALL_POPULATIONS':
            registries={r['registry_id'] for r in roster}
            cells={rid:all_members(cells[u] for u in units if info[u]['registry_id']==rid) for rid in registries}
            base=cells
        tally=Counter(cells.values())
        n=sum(tally.values())-tally[NA]
        assert t['N']==n and t['complete']==tally[D]+tally[R] and t['unknown']==tally[U] and t['bounded_not_complete']==tally[B]
        assert t['not_applicable']==tally[NA]
        assert t['complete_direct_supported']==tally[D] and t['complete_requires_derivation']==tally[R]
        assert t['unknown_introduced_by_proof_withholding']==sum(v==U and base[k] in (R,D) for k,v in cells.items())
        assert t['identification_lower']==((tally[D]+tally[R])/n if n else None)
        assert t['identification_upper']==((n-tally[B])/n if n else None)
        for lbl,field in [(D,'direct_supported_ids'),(R,'derived_required_ids'),(U,'unknown_ids'),(B,'bounded_not_complete_ids')]:
            assert set(t[field])=={k for k,v in cells.items() if v==lbl}
    return {'all_position_identities_verified':len(grid),'independently_checked_aggregate_rows':len(rows),'full_grid_states':dict(Counter(grid.values()))}
