"""Campaign 83 measurement contract. No model selection or execution policy."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

VERSION = 'campaign83_fixed_evaluation_v2'
SEPARATE_VERSION = 'campaign83_separate_evaluation_v3'
QUESTIONS = ['What is shown in the picture?', 'Describe something you can see.',
             'What do you know about the world?']
PROTOCOL = {
    'objective': 'target_only_teacher_forced_nll_nats',
    'completion_tokenization': {'add_special_tokens': False, 'padding': False, 'truncation': False},
    'terminal_eos': 'exactly_one', 'prompt_weight': 0, 'padding_weight': 0,
    'aggregation': 'token_micro_by_modality_and_condition',
    'decoding': 'raw_logits_greedy_no_processors_no_cache', 'max_new_tokens': 32,
    'normalization': 'strip_outer_whitespace_remove_terminal_eos_only',
    'automatic_decisions': False, 'maximum_total_epochs': 3,
}

def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''): h.update(block)
    return h.hexdigest()

def load_plan(path, expected_hash):
    path = Path(path)
    if not expected_hash or digest(path) != expected_hash:
        raise ValueError('fixed evaluation manifest hash differs')
    plan = json.loads(path.read_text())
    if plan.get('schema_version') not in (VERSION, SEPARATE_VERSION) or plan.get('protocol') != PROTOCOL:
        raise ValueError('unsupported fixed evaluation protocol')
    examples = plan.get('examples', [])
    ids = [e['id'] for e in examples]
    if not examples or len(ids) != len(set(ids)):
        raise ValueError('unique evaluation example IDs required')
    historical = [e for e in examples if e.get('role') == 'historical_question']
    if [e['prompt'] for e in historical] != QUESTIONS or any(e.get('target') is not None for e in historical):
        raise ValueError('historical questions must remain answer-withheld without targets')
    pictures = [e for e in examples if e.get('role') == 'historical_picture']
    if [e.get('concept') for e in pictures] != ['number', 'half', 'value']:
        raise ValueError('historical number/half/value images required')
    for e in examples:
        if e.get('modality') not in ('text', 'image') or not e.get('prompt'):
            raise ValueError('example requires modality and prompt')
        if e.get('subset') not in ('routine', 'final_untouched'):
            raise ValueError('explicit subset required')
        if e.get('overlap') not in ('training_overlap', 'independent', 'fixture'):
            raise ValueError('explicit overlap disclosure required')
        if not e.get('source_receipt') or not e.get('overlap_receipt'):
            raise ValueError('source and overlap receipts required')
        if e.get('target') is not None and (not isinstance(e['target'], str) or not e['target'].strip()):
            raise ValueError('target must be a nonblank completion or null')
        if e['modality'] == 'image':
            if e.get('conditions') != ['correct', 'swapped', 'blank', 'text_only']:
                raise ValueError('all image controls required')
            if e.get('swap_example_id') not in ids or e['swap_example_id'] == e['id']:
                raise ValueError('explicit distinct swapped input required')
            for key in ('asset_sha256', 'feature_path', 'feature_sha256'):
                if not e.get(key): raise ValueError('exact image and feature identity required')
    if not plan.get('tokenizer_identity') or not plan.get('model_receipts'):
        raise ValueError('frozen tokenizer/model/processor identities required')
    required = {'schema_version', 'class', 'vocabulary_sha256', 'backend_definition_sha256', 'special_tokens_map', 'model_config'}
    if set(plan['tokenizer_identity']) != required or plan['tokenizer_identity']['schema_version'] != 'campaign83_tokenizer_definition_v2':
        raise ValueError('versioned tokenizer definition identity required; old manifests are not migrated implicitly')
    return plan

def validate_request(*, recorder, persistent, image_learning, representation, sessions, events):
    if recorder or persistent or not image_learning or representation != 'learned_16':
        raise ValueError('fixed full-course evaluation requires legacy recorder off, learned_16, image learning on, persistence off')
    if (sessions, events) != (31, 1000):
        raise ValueError('fixed full-course evaluation requires 31 sessions / 1000 maximum image events')

def exposure_receipt(epoch_index, sessions, text, image, preliminary):
    expected = (3022 * (epoch_index + 1), 30220 * (epoch_index + 1), 6044 * (epoch_index + 1))
    complete = sessions == 31 and (text, image, preliminary) == expected
    return {'schema_version': VERSION, 'epoch_index': epoch_index, 'sessions': sessions,
            'text': text, 'image': image, 'preliminary': preliminary,
            'expected_cumulative': list(expected), 'course_complete': complete,
            'epoch_text': text - 3022 * epoch_index,
            'epoch_image': image - 30220 * epoch_index,
            'epoch_preliminary': preliminary - 6044 * epoch_index}

def validate_completed(progress):
    receipt = exposure_receipt(progress['epoch_index'], progress['sessions_completed'],
        progress['text_events_consumed'], progress['visual_events_consumed'], progress['preliminary_image_forwards'])
    if progress.get('course_complete') is not True or not receipt['course_complete']:
        raise ValueError('partial exposure is not a completed course')
    if not 0 <= progress['epoch_index'] < 2:
        raise ValueError('maximum three total completed epochs; no further resume')
    return receipt

def audit_course(manifest_path, expected_hash):
    """Verify actual ordered blocks, event bytes and unique images before learning."""
    path = Path(manifest_path)
    if digest(path) != expected_hash: raise ValueError('course manifest hash differs')
    manifest = json.loads(path.read_text())
    if len(manifest['sessions']) != 31: raise ValueError('course requires 31 sessions')
    ordinal = 1; images = set(); receipts = []; historical = []
    for i, session in enumerate(manifest['sessions']):
        p = Path(session['events_path'])
        if not p.is_absolute(): p = path.parent / p
        if digest(p) != session['events_sha256']: raise ValueError('course event hash differs')
        events = json.loads(p.read_text())
        if i == 0:
            historical = [{k:e[k] for k in ('ordinal','concept','asset_sha256')} for e in events[::10][:3]]
        expected = 220 if i == 30 else 1000
        if len(events) != expected: raise ValueError('course event count differs')
        for start in range(0, len(events), 10):
            block = events[start:start+10]
            if {int(e['ordinal']) for e in block} != {ordinal} or len({e['concept'] for e in block}) != 1:
                raise ValueError('course block/order differs')
            ordinal += 1
            images.update(e['asset_sha256'] for e in block)
        receipts.append({'session': i, 'events': len(events), 'sha256': digest(p)})
    if ordinal != 3023 or len(images) != 24801: raise ValueError('course concept/unique image counts differ')
    return {'manifest_sha256': expected_hash, 'sessions': receipts, 'text': 3022,
            'image': 30220, 'unique_images': 24801, 'preliminary_forwards': 6044, 'historical':historical}


def validate_launch_plan(plan, root, course):
    """Require reviewable frozen input receipts; no readiness inferred from loss."""
    if plan.get('launch_ready') is not True or any(e['overlap'] == 'fixture' for e in plan['examples']):
        raise ValueError('baseline requires reviewed exact examples and source/overlap receipts')
    historical = [e for e in plan['examples'] if e['role'] == 'historical_picture']
    if [(e['concept'], e['asset_sha256']) for e in historical] != [(e['concept'],e['asset_sha256']) for e in course['historical']]:
        raise ValueError('historical images must match the authorized first number/half/value events')
    if any(e['overlap'] != 'training_overlap' or e['subset'] != 'routine' for e in historical):
        raise ValueError('historical pictures are routine training-overlap observations')
    targets = [e for e in plan['examples'] if e.get('target') is not None]
    if {e['modality'] for e in targets} != {'text','image'}:
        raise ValueError('separate text and image completion objectives required')
    if not {'early','middle','late'} <= {e.get('course_position') for e in targets if e['role']=='retention'}:
        raise ValueError('predeclared early/middle/late retention examples required')
    if not plan.get('generalization_scope') or not plan.get('untouched_subset_disposition'):
        raise ValueError('explicit generalization scope and untouched-subset disposition required')
    for e in plan['examples']:
        for key in ('source_receipt','overlap_receipt'):
            r = e[key]
            if not isinstance(r,dict) or set(r) != {'path','sha256'}:
                raise ValueError('baseline source/overlap receipt must have exact path and SHA256')
            p = Path(r['path'])
            if not p.is_absolute(): p = Path(root) / p
            if digest(p) != r['sha256']: raise ValueError('source/overlap receipt bytes differ')
    if not plan['tokenizer_identity']['backend_definition_sha256']:
        raise ValueError('full tokenizer definition and renderer config identities required')


def resume_position(progress, expected_config, *, initialization_retry=False):
    """Exact v3 runtime restart bookkeeping; synthetic callers are not exposure evidence."""
    if progress.get('experiment_config') != expected_config:
        raise ValueError('resume controls do not match the experiment snapshot')
    if initialization_retry:
        if any(progress.get(k, 0) != 0 for k in ('epoch_index', 'sessions_completed',
                'events_consumed', 'text_events_consumed', 'visual_events_consumed', 'preliminary_image_forwards')):
            raise ValueError('initialization retry requires zero exposure')
        return 0, 0
    validate_completed(progress)
    if progress.get('events_consumed') != progress['text_events_consumed'] + progress['visual_events_consumed']:
        raise ValueError('cumulative exposure total differs')
    return progress['epoch_index'] + 1, 0
