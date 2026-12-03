"""Research rebuild stays in quarantine. The 11-topic seed is not replaced."""
import json, pathlib, unittest
import knowledge, research_quarantine

ROOT=pathlib.Path(__file__).resolve().parents[1]

class Quarantine(unittest.TestCase):
    def test_seed_is_unchanged_and_drafts_are_not_active(self):
        seed=(ROOT/'research'/'seed_kb.json').read_bytes()
        self.assertEqual(len(knowledge.TOPICS),11)
        self.assertEqual(len(knowledge.SOURCES),5)
        self.assertTrue(all(t['review_status']=='NOT_REVIEWED' for t in knowledge.TOPICS.values()))
        q=research_quarantine.public()
        self.assertFalse(q['promotion_allowed'])
        self.assertFalse(q['scientific_acceptance'])
        self.assertEqual(q['coverage']['EVIDENCE_GAP'],268)
        self.assertEqual(q['coverage']['LOCAL_SEED_EDITORIAL_MATCH'],32)
        self.assertEqual(set(knowledge.TOPICS), set(json.loads((ROOT/'research'/'quarantine'/'SOURCE_MAPPING.json').read_text())['local_topic_ids']))
        self.assertTrue(seed.startswith(b'{'))
        self.assertEqual(q['receipt']['seed_matches_exec07_reference'], True)
        self.assertEqual(q['receipt']['verify_bundle'], 'PASS')
        self.assertTrue(all(s['image_status']=='NOT_RUN' for s in q['visual_styles']))
        self.assertTrue(all(p['runtime_status']!='PASS' for p in q['providers']))
        js=(ROOT/'static'/'site.js').read_text(encoding='utf-8')
        self.assertIn('researchQuarantine', js)
        self.assertIn('/api/research/quarantine', (ROOT/'studio.py').read_text(encoding='utf-8'))

if __name__=='__main__':
    unittest.main()
