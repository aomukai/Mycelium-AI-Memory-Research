"""Roadmap context and Luna's narrow claim-to-design check (stdlib, no model calls).

Attested reasoning is not proof of model identity or scientific correctness.
"""
import argparse
import json
import re
from training import wiki_gate as gate

CONTEXT_FILES = ('docs/RESEARCH_OBJECTIVE.md', 'docs/ARCHITECTURE_TECH_TREE.md',
                 'docs/CELL_LIFECYCLE_ROADMAP.md', 'docs/DESIGN_FEATURE_REGISTER.md')


def context(root):
    files = {p:gate.inside(root,p).read_bytes() for p in CONTEXT_FILES}
    if any(not raw.strip() for raw in files.values()):
        raise ValueError('required architecture context is empty')
    return {'hashes': {p:gate.digest(raw) for p,raw in files.items()},
            'documents': {p:raw.decode() for p,raw in files.items()}}


def prompt_context(root, *, snapshot=None):
    ctx = context(root) if snapshot is None else snapshot
    # Full documents remain available and revision-bound, but are not copied into
    # every invocation. The map and all feature names preserve the destination.
    docs = ctx['documents']
    features = []
    for line in docs['docs/DESIGN_FEATURE_REGISTER.md'].splitlines():
        if re.match(r'\| D[0-9]{2} \|', line):
            cells = line.split('|')
            features.append(cells[1].strip() + ': ' + cells[2].strip())
    return ('\n\nCurrent architecture map (design commitments, not measured capability):\n'
            + docs['docs/ARCHITECTURE_TECH_TREE.md']
            + '\nCommitted feature index:\n' + '\n'.join(features)
            + '\nCurrent reference revisions (SHA256):\n' + json.dumps(ctx['hashes'],ensure_ascii=False)
            + '\nWhen choosing or checking a next step, read RESEARCH_OBJECTIVE plus the '
            'target feature rows and relevant lifecycle stage/dependency/acceptance sections '
            'at the paths above, and original supporting evidence. Do not bulk-load all four '
            'documents or the entire wiki. Consult unrelated features only if a dependency '
            'or alternative makes them relevant. The compact map/index is not enough to '
            'approve a proposal. Use AGENTS.md for workflow and docs/CAMPAIGN_ALIGNMENT.md '
            'for successor/plan checks. Hashes attest revision, not comprehension.\n')


def validate(root, check, *, require_aligned=False, successor=False):
    if not isinstance(check,dict):raise ValueError('Luna target-alignment check required')
    fields=('reviewer_run_id','claimed_target','actual_test','blocker','scope_limits','reason')
    if successor:fields+=('source_campaign_id','next_campaign_title','next_campaign_goal')
    for name in fields:
        if not isinstance(check.get(name),str) or not check[name].strip():
            raise ValueError('alignment field required: '+name)
    if check.get('reviewer_model')!='gpt-6-luna':raise ValueError('actual Luna alignment attestation required')
    if not re.fullmatch(r'L[1-8]',check.get('stage','')):raise ValueError('alignment needs lifecycle stage L1–L8')
    ids=check.get('feature_ids')
    if not isinstance(ids,list) or not ids or any(not isinstance(x,str) or not re.fullmatch(r'D(?:0[1-9]|1[0-9]|2[0-7])',x) for x in ids):
        raise ValueError('alignment needs feature IDs from the current register')
    if check.get('verdict') not in ('aligned','revise','insufficient_evidence'):
        raise ValueError('unknown alignment verdict')
    if require_aligned and check['verdict']!='aligned':raise ValueError('Luna has not found the proposed target aligned')
    if check.get('roadmap_hashes')!=context(root)['hashes']:
        raise ValueError('architecture context changed or missing; Luna must reread and refile alignment')
    refs=check.get('evidence')
    if not isinstance(refs,dict) or not refs:raise ValueError('alignment requires original proposal/evidence hashes')
    for path,sha in refs.items():
        if path in CONTEXT_FILES or path.startswith('wiki/inbox/'):
            raise ValueError('alignment evidence must include stable proposal/design evidence, not context or cut inbox')
        if gate.digest(gate.inside(root,path).read_bytes())!=sha:
            raise ValueError('alignment evidence changed: '+path)
    return check


def check_successor(root, source_campaign_id, title, goal):
    s=gate.state(root)
    candidates=[r for r in s['records'].values() if isinstance(r.get('campaign_alignment'),dict)
        and all(r['campaign_alignment'].get(k)==v for k,v in {
            'source_campaign_id':source_campaign_id,'next_campaign_title':title,'next_campaign_goal':goal}.items())]
    if not candidates:raise ValueError('No Luna-filed alignment for this exact successor campaign')
    # A newer rejection supersedes an earlier pass for the same proposal scope.
    r=max(candidates,key=lambda x:x['filed_at'])
    receipt=gate.check_receipt(root,s,r['last_receipt'],False)
    page=next((p for p in receipt['pages'] if p['id']==r['id']),{})
    if (page.get('campaign_alignment')!=r['campaign_alignment'] or
        page.get('sha256')!=r['page_sha256'] or
        gate.digest(gate.inside(root,r['page']).read_bytes())!=r['page_sha256']):
        raise ValueError('successor alignment does not match its filed receipt/page')
    validate(root,r['campaign_alignment'],require_aligned=True,successor=True)
    return {'record':r['id'],'receipt':r['last_receipt']}


def check_output(root, source_campaign_id, output):
    action=output.get('action',{})
    if action.get('kind')!='conclude_campaign':return None
    with gate.locked(root):
        return check_successor(root,source_campaign_id,action.get('next_campaign_title'),action.get('next_campaign_goal'))


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    sub.add_parser('context')
    q=sub.add_parser('check-successor');q.add_argument('--source-campaign-id',required=True)
    q.add_argument('--title',required=True);q.add_argument('--goal',required=True)
    a=p.parse_args()
    try:
        gate.require_execution_host()
        if a.action=='context':result=context(gate.ROOT)
        else:
            with gate.locked(gate.ROOT):result=check_successor(gate.ROOT,a.source_campaign_id,a.title,a.goal)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ValueError,OSError,KeyError) as exc:raise SystemExit('Campaign alignment blocked: '+str(exc))


if __name__=='__main__':main()
