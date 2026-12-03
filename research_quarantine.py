"""Read-only quarantine for the 2026-12-03 research rebuild.

Drafts stay out of the active topic seed. Nothing here is approved evidence.
"""
import json
from pathlib import Path
import knowledge
ROOT=Path(__file__).resolve().parent/'research'/'quarantine'

def load():
    index=json.loads((ROOT/'index.json').read_text(encoding='utf-8'))
    receipt=json.loads((ROOT/'IMPORT_RECEIPT.json').read_text(encoding='utf-8'))
    if index.get('promotion_allowed') is not False or receipt.get('promotion_allowed') is not False:
        raise RuntimeError('Research quarantine must not allow promotion')
    if index['active_topic_ids']!=[t['topic_id'] for t in knowledge.KB['topics']]:
        raise RuntimeError('Active topics drifted from the preserved seed')
    if any(t['review_status']!='NOT_REVIEWED' for t in knowledge.KB['topics']):
        raise RuntimeError('Seed review status changed')
    return index|{'receipt':{k:receipt[k] for k in ('verify_bundle','verify_scope','seed_matches_exec07_reference','archive_sha256','human_review','live_provider')}}

def public():
    q=load()
    return {k:q[k] for k in (
        'status','promotion_allowed','human_review','external_source_verification','live_provider','image_generation',
        'scientific_acceptance','active_topics','active_sources','coverage','coverage_note','age_bands','domains',
        'visual_styles','visual_prompt_count','language_topics','vocabulary_count','vocabulary_age_norms',
        'sentence_templates','sentence_examples','genres','synthetic_stories','synthetic_story_images','providers',
        'product_scores','competitors','source_registry_records','canonical_mapping','raw_exports_imported','receipt')}
