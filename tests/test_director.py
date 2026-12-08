import copy
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'game/python-packages'))
from mia_cue.director import DirectorDocument, normalize_document, new_document


class ScreenDirectorTests(unittest.TestCase):
    def test_geometry_import_keeps_entire_box_inside_stage(self):
        source = new_document()
        source['scenes']['lab'].update(dialogue_x=.8, dialogue_y=.9, dialogue_w=.7, dialogue_h=.3)
        s = normalize_document(source)['scenes']['lab']
        self.assertAlmostEqual(s['dialogue_x'], .3)
        self.assertAlmostEqual(s['dialogue_y'], .7)

    def test_invalid_load_does_not_replace_work_or_undo_history(self):
        model = DirectorDocument()
        model.set('text_size', 34)
        before = copy.deepcopy(model.document)
        count = len(model.undo_stack)
        bad = new_document()
        bad['scenes']['eden']['dim'] = float('nan')
        with self.assertRaises(ValueError):
            model.load(bad)
        self.assertEqual(model.document, before)
        self.assertEqual(len(model.undo_stack), count)

    def test_undo_redo_restores_cross_scene_copy_and_preserves_images(self):
        model = DirectorDocument()
        model.selected = 'lab'
        model.set('background', 'images/lab.png')
        model.selected = 'prologue'
        model.set('text_size', 34)
        model.copy_all()
        self.assertEqual(model.document['scenes']['lab']['text_size'], 34)
        self.assertEqual(model.document['scenes']['lab']['background'], 'images/lab.png')
        model.undo()
        self.assertEqual(model.document['scenes']['lab']['text_size'], 26)
        model.redo()
        self.assertEqual(model.document['scenes']['lab']['text_size'], 34)

    def test_paths_and_types_are_validated(self):
        for value in ('../secret.png', 'C:/file.png', '/tmp/a.png', 'https://site/a.png', 'images/script.js'):
            model = DirectorDocument()
            with self.assertRaises(ValueError, msg=value):
                model.set('background', value)
        model = DirectorDocument()
        for key, value in [('show_clock', 1), ('text_color', '#GGGGGG'), ('dim', True)]:
            with self.assertRaises(ValueError, msg=key):
                model.set(key, value)

    def test_saved_baseline_tracks_real_changes_and_undo(self):
        model = DirectorDocument()
        self.assertFalse(model.dirty)
        model.set('name_size', 32)
        self.assertTrue(model.dirty)
        model.mark_clean()
        self.assertFalse(model.dirty)
        model.set('name_size', 34)
        model.undo()
        self.assertFalse(model.dirty)

    def test_scenes_are_independent_and_forward_fields_are_ignored(self):
        source = new_document()
        source['scenes']['prologue']['future_option'] = 'value'
        model = DirectorDocument(source)
        model.set('text_size', 32)
        self.assertEqual(model.document['scenes']['lab']['text_size'], 26)
        self.assertNotIn('future_option', model.settings)


if __name__ == '__main__':
    unittest.main()
