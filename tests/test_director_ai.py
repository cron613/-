import copy
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'game/python-packages'))
from mia_cue.director import DirectorDocument, new_document
from mia_cue.director_ai import DirectorAI, revision, action_schema


def request(*commands, **extra):
    return dict(schema='mia.screen-actions', version=1, commands=list(commands), **extra)


class DirectorAITests(unittest.TestCase):
    def setUp(self):
        self.model = DirectorDocument()
        self.api = DirectorAI(self.model, ['images/lab.png'])

    def test_dry_run_returns_diff_without_mutating_or_undo_entry(self):
        old = copy.deepcopy(self.model.document)
        result = self.api.apply(request({'op': 'set', 'scene': '연구실', 'values': {'text_size': 30}}, dry_run=True))
        self.assertTrue(result['ok'])
        self.assertFalse(result['applied'])
        self.assertEqual(result['changes'][0]['before'], 26)
        self.assertEqual(self.model.document, old)
        self.assertFalse(self.model.undo_stack)

    def test_batch_is_atomic_when_later_command_is_invalid(self):
        old = copy.deepcopy(self.model.document)
        result = self.api.apply(request({'op': 'set', 'scene': 'lab', 'values': {'text_size': 30}}, {'op': 'set', 'scene': 'eden', 'values': {'typo': 12}}))
        self.assertFalse(result['ok'])
        self.assertEqual(result['error']['code'], 'INVALID_KEYS')
        self.assertEqual(result['error']['details']['command_index'], 1)
        self.assertEqual(self.model.document, old)
        self.assertFalse(self.model.undo_stack)

    def test_entire_batch_is_one_undo_step(self):
        old = copy.deepcopy(self.model.document)
        result = self.api.apply(request({'op': 'set', 'scene': 'lab', 'values': {'text_size': 30}}, {'op': 'copy', 'source': 'lab', 'targets': ['eden', 'corridor']}))
        self.assertTrue(result['applied'])
        self.assertEqual(len(self.model.undo_stack), 1)
        self.model.undo()
        self.assertEqual(self.model.document, old)
        self.model.redo()
        self.assertEqual(self.model.document['scenes']['eden']['text_size'], 30)

    def test_stale_revision_rejects_without_overwriting_manual_edit(self):
        token = self.api.inspect()['revision']
        self.model.set('name_size', 34)
        result = self.api.apply(request({'op': 'reset', 'scene': 'prologue'}, base_revision=token))
        self.assertEqual(result['error']['code'], 'REVISION_CONFLICT')
        self.assertEqual(self.model.settings['name_size'], 34)

    def test_idempotency_replays_original_receipt_and_rejects_reused_id(self):
        action = request({'op': 'set', 'scene': 'lab', 'values': {'text_size': 30}}, request_id='one')
        first = self.api.apply(action)
        replay = self.api.apply(action)
        self.assertTrue(replay['replayed'])
        self.assertEqual(first['revision'], replay['revision'])
        self.assertEqual(len(self.model.undo_stack), 1)
        action['commands'][0]['values']['text_size'] = 32
        self.assertEqual(self.api.apply(action)['error']['code'], 'REQUEST_ID_CONFLICT')

    def test_out_of_range_and_bad_geometry_are_not_silently_clamped(self):
        for values, code in [({'text_size': 999}, 'OUT_OF_RANGE'), ({'dialogue_x': .8}, 'INVALID_GEOMETRY'), ({'padding': 2.5}, 'INVALID_VALUE'), ({'dim': True}, 'OUT_OF_RANGE')]:
            result = self.api.apply(request({'op': 'set', 'scene': 'lab', 'values': values}))
            self.assertEqual(result['error']['code'], code)
        self.assertFalse(self.model.dirty)

    def test_path_traversal_rejected_and_unconnected_image_reported(self):
        result = self.api.apply(request({'op': 'set', 'scene': 'lab', 'values': {'background': '../private.png'}}))
        self.assertFalse(result['ok'])
        result = self.api.apply(request({'op': 'set', 'scene': 'lab', 'values': {'background': 'images/new.png'}}))
        self.assertTrue(result['ok'])
        self.assertEqual(result['warnings'][0]['code'], 'IMAGE_NOT_CONNECTED')

    def test_copy_preserves_target_images(self):
        self.model.selected = 'eden'
        self.model.set('background', 'images/eden.png')
        self.api.apply(request({'op': 'preset', 'scene': 'lab', 'name': 'readable'}, {'op': 'copy', 'source': 'lab', 'targets': ['eden']}))
        self.assertEqual(self.model.settings['background'], 'images/eden.png')
        self.assertEqual(self.model.settings['text_size'], 30)

    def test_request_rejects_unknown_operations_and_wrong_types(self):
        for action in [request({'op': 'eval', 'code': '1+1'}), request({'op': 'reset', 'scene': 'unknown'}), request({'op': 'copy', 'source': 'lab', 'targets': ['eden'], 'preserve_images': None}), request({'op': 'reset', 'scene': 'lab'}, request_id=None)]:
            self.assertFalse(self.api.apply(action)['ok'])

    def test_canonical_revision_and_read_snapshot(self):
        source = new_document()
        source['scenes']['lab']['dim'] = 0
        self.assertEqual(revision(source), revision(new_document()))
        state = self.api.inspect('연구실')
        state['settings']['text_size'] = 99
        self.assertEqual(self.model.document['scenes']['lab']['text_size'], 26)
        self.assertEqual(len(state['revision']), 64)
        self.assertEqual(action_schema()['properties']['commands']['maxItems'], 100)

    def test_cli_no_output_is_read_only_and_output_is_valid_game_document(self):
        with tempfile.TemporaryDirectory() as folder:
            src = pathlib.Path(folder) / 'input.json'
            src.write_text(json.dumps(new_document()), encoding='utf-8')
            old = src.read_bytes()
            data = json.dumps(request({'op': 'set', 'scene': 'lab', 'values': {'text_size': 32}}))
            command = [sys.executable, str(ROOT / 'tools/screen_director_cli.py'), 'apply', '--input', str(src), '--request', '-']
            result = subprocess.run(command, input=data, text=True, capture_output=True, check=True)
            self.assertFalse(json.loads(result.stdout)['persisted'])
            self.assertEqual(src.read_bytes(), old)
            out = pathlib.Path(folder) / 'result.json'
            result = subprocess.run(command + ['--output', str(out)], input=data, text=True, capture_output=True, check=True)
            self.assertTrue(json.loads(result.stdout)['persisted'])
            self.assertEqual(json.loads(out.read_text())['scenes']['lab']['text_size'], 32)
            self.assertEqual(src.read_bytes(), old)

    def test_cli_failure_keeps_existing_output_intact(self):
        with tempfile.TemporaryDirectory() as folder:
            out = pathlib.Path(folder) / 'existing.json'
            out.write_text('original', encoding='utf-8')
            bad = json.dumps(request({'op': 'set', 'scene': 'lab', 'values': {'text_size': 999}}))
            result = subprocess.run([sys.executable, str(ROOT / 'tools/screen_director_cli.py'), 'apply', '--request', '-', '--output', str(out)], input=bad, text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(json.loads(result.stdout)['ok'])
            self.assertEqual(out.read_text(), 'original')


if __name__ == '__main__':
    unittest.main()
