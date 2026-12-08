"""Portable screen direction document. No Ren'Py or browser dependency."""
import copy
import math
import re

SCENES = [('prologue', '프롤로그'), ('lab', '연구실'), ('memory', '과거 · 부엌'),
          ('phone', '통화'), ('corridor', '복도'), ('eden', '에덴'), ('tail', '여백')]
DEFAULTS = dict(dialogue_x=.13, dialogue_y=.75, dialogue_w=.74, dialogue_h=.22,
                padding=24, text_size=26, name_size=28, line_spacing=8,
                box_opacity=.72, text_color='#EEEEEE', name_color='#FFFFFF',
                box_color='#101010', show_name=True, show_clock=True,
                clock_x=.98, clock_y=.035, clock_size=22, clock_color='#999999',
                choice_x=.5, choice_y=.45, choice_size=26, choice_spacing=18,
                background='', overlay='', overlay_opacity=.3, dim=0.,
                fit='cover', quick_menu=False)
RANGES = dict(dialogue_x=(0, .9), dialogue_y=(0, .95), dialogue_w=(.2, 1),
              dialogue_h=(.12, .7), padding=(0, 72), text_size=(16, 56),
              name_size=(16, 56), line_spacing=(0, 24), box_opacity=(0, 1),
              clock_x=(.02, .98), clock_y=(.02, .95), clock_size=(14, 42),
              choice_x=(.1, .9), choice_y=(.1, .85), choice_size=(16, 46),
              choice_spacing=(0, 48), overlay_opacity=(0, 1), dim=(0, 1))
INTEGERS = {k for k, v in DEFAULTS.items() if type(v) is int}

def safe_path(value):
    if not isinstance(value, str):
        raise ValueError('음원/이미지 경로는 문자열이어야 합니다.')
    value = value.strip().replace('\\', '/')
    if value.startswith('/') or ':' in value or '..' in value.split('/'):
        raise ValueError('game 폴더 안의 상대 경로만 사용할 수 있습니다.')
    if value and not value.lower().endswith(('.png', '.jpg', '.jpeg', '.webp')):
        raise ValueError('지원 이미지: PNG, JPG, WEBP')
    return value

def normalize_settings(source):
    if not isinstance(source, dict):
        raise ValueError('장면 설정이 올바르지 않습니다.')
    result = copy.deepcopy(DEFAULTS)
    for key, default in DEFAULTS.items():
        value = source.get(key, default)
        if key in RANGES:
            if type(value) not in (float, int) or not math.isfinite(value):
                raise ValueError('%s: 유한한 숫자가 필요합니다.' % key)
            low, high = RANGES[key]
            value = max(low, min(high, value))
            value = int(round(value)) if key in INTEGERS else round(value, 4)
        elif type(default) is bool:
            if type(value) is not bool:
                raise ValueError('%s: true/false가 필요합니다.' % key)
        elif key.endswith('_color'):
            if not isinstance(value, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', value):
                raise ValueError('%s: #RRGGBB 색상을 입력하세요.' % key)
            value = value.upper()
        elif key in ('background', 'overlay'):
            value = safe_path(value)
        elif key == 'fit' and value not in ('cover', 'contain'):
            raise ValueError('fit은 cover 또는 contain이어야 합니다.')
        result[key] = value
    # Keep the complete dialogue box inside the stage, including imported files.
    result['dialogue_x'] = round(min(result['dialogue_x'], 1 - result['dialogue_w']), 4)
    result['dialogue_y'] = round(min(result['dialogue_y'], 1 - result['dialogue_h']), 4)
    return result

def new_document():
    return dict(schema='mia.screen-director', version=1,
                scenes={key: copy.deepcopy(DEFAULTS) for key, _ in SCENES})

def normalize_document(source):
    if not isinstance(source, dict) or source.get('schema') != 'mia.screen-director' or source.get('version') != 1:
        raise ValueError('지원하는 MIA 화면 감독 파일이 아닙니다. (version 1)')
    raw = source.get('scenes')
    if not isinstance(raw, dict):
        raise ValueError('scenes 객체가 필요합니다.')
    result = new_document()
    for key, _ in SCENES:
        result['scenes'][key] = normalize_settings(raw.get(key, {}))
    return result

class DirectorDocument:
    def __init__(self, source=None):
        self.document = normalize_document(source) if source is not None else new_document()
        self.selected = 'prologue'
        self.undo_stack = []
        self.redo_stack = []
        self.clean = copy.deepcopy(self.document)

    @property
    def settings(self):
        return self.document['scenes'][self.selected]

    @property
    def dirty(self):
        return self.document != self.clean

    def checkpoint(self):
        self.undo_stack.append(copy.deepcopy(self.document))
        self.undo_stack = self.undo_stack[-80:]
        self.redo_stack.clear()

    def set(self, key, value):
        if key not in DEFAULTS:
            raise ValueError('알 수 없는 화면 속성: ' + key)
        candidate = dict(self.settings, **{key: value})
        normalized = normalize_settings(candidate)
        if normalized != self.settings:
            self.checkpoint()
            self.document['scenes'][self.selected] = normalized

    def preset(self, name):
        presets = {'quiet': dict(box_opacity=0., dialogue_x=.16, dialogue_w=.68, text_size=26),
                   'readable': dict(box_opacity=.9, dialogue_x=.1, dialogue_w=.8, text_size=30),
                   'system': dict(box_opacity=.85, dialogue_x=.16, dialogue_w=.68,
                                  dialogue_y=.38, dialogue_h=.25, show_name=False),
                   'default': DEFAULTS}
        if name not in presets:
            raise ValueError('알 수 없는 프리셋')
        self.checkpoint()
        self.document['scenes'][self.selected] = normalize_settings(dict(self.settings, **presets[name]))

    def copy_all(self):
        self.checkpoint()
        current = copy.deepcopy(self.settings)
        for key in self.document['scenes']:
            # Keep each scene's image assignments.
            assets = {k: self.document['scenes'][key][k] for k in ('background', 'overlay')}
            self.document['scenes'][key] = dict(current, **assets)

    def undo(self):
        if self.undo_stack:
            self.redo_stack.append(copy.deepcopy(self.document))
            self.document = self.undo_stack.pop()

    def redo(self):
        if self.redo_stack:
            self.undo_stack.append(copy.deepcopy(self.document))
            self.document = self.redo_stack.pop()

    def load(self, source):
        validated = normalize_document(source)
        self.checkpoint()
        self.document = validated

    def mark_clean(self):
        self.clean = copy.deepcopy(self.document)
