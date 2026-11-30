import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import wiki_campaign as shared
import wiki_context_campaign as campaign
import wiki_eof_campaign as paired


class ContextCampaignTests(unittest.TestCase):
    def test_first_request_allows_only_known_literal_replacements(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = []
            for name in ('old', 'new'):
                root = Path(folder) / name; root.mkdir(); paths.append(root / 'index.ts')
                (root / 'lfm3-focus-profile.ts').write_text(f'const GUIDANCE = "{name} guidance";\n')
                (root / 'lfm3-focus.ts').write_text(f'return {{ name: "md_focus", description: "{name} description",\n')
            control = {'messages': [{'role': 'system', 'content': 'common\n\nold guidance'}, {'role': 'user', 'content': 'original'}], 'tools': [{'function': {'name': 'md_focus', 'description': 'old description', 'parameters': {'same': True}}}], 'seed': 2311}
            treatment = copy.deepcopy(control); treatment['messages'][0]['content'] = 'common\n\nnew guidance'; treatment['tools'][0]['function']['description'] = 'new description'
            check = lambda value: campaign.compare_requests(json.dumps(control), json.dumps(value), *paths)
            check(treatment)
            for fault in ('prompt', 'sampling', 'schema', 'system'):
                value = copy.deepcopy(treatment)
                if fault == 'prompt': value['messages'][1]['content'] = 'hint'
                if fault == 'sampling': value['seed'] = 2312
                if fault == 'schema': value['tools'][0]['function']['parameters'] = {}
                if fault == 'system': value['messages'][0]['content'] = 'different\n\nnew guidance'
                with self.assertRaisesRegex(RuntimeError, 'beyond'): check(value)

    def test_second_seed_is_not_implicitly_collectable(self):
        with tempfile.TemporaryDirectory() as folder:
            args = SimpleNamespace(work=Path(folder), seed=2312)
            shared.new_json(args.work / 'campaign-manifest.json', {})
            with patch.object(paired, 'verify'):
                with self.assertRaisesRegex(RuntimeError, 'second-seed review gate'):
                    paired.collect(args, paired.Study({}, campaign.SEEDS, campaign.PLAN))

    def test_optional_package_map_is_independently_committed(self):
        args = SimpleNamespace(conditions={'baseline': {'package': '/old/index.ts'}, 'candidate': {'package': '/new/index.ts'}})
        with patch.object(shared, 'package_files', side_effect=lambda path: {str(path): 'hash'}):
            self.assertEqual(paired.condition_packages(args), {'baseline': {'/old/index.ts': 'hash'}, 'candidate': {'/new/index.ts': 'hash'}})


if __name__ == '__main__': unittest.main()
