"""Deterministic AI-facing operations; never evaluates code or starts a model."""
import copy
import hashlib
import json
import math
from collections import OrderedDict
from .director import DEFAULTS, RANGES, SCENES, DirectorDocument, normalize_document

ALIASES = {title: key for key, title in SCENES}
ALIASES.update({'과거': 'memory', '부엌': 'memory'})
PRESET_NAMES = ('quiet', 'readable', 'system', 'default')


class ActionError(ValueError):
    def __init__(self, code, message, details=None):
        super().__init__(message)
        self.code, self.details = code, details or {}


def canonical(value):
    def clean(v):
        if isinstance(v, dict):
            return {k: clean(x) for k, x in v.items()}
        if isinstance(v, list):
            return [clean(x) for x in v]
        if type(v) is float and v.is_integer():
            return int(v)
        return v
    return json.dumps(clean(value), ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def revision(document):
    return hashlib.sha256(canonical(document).encode('utf-8')).hexdigest()


def scene_id(name):
    if not isinstance(name, str):
        raise ActionError('INVALID_SCENE', 'scene에는 장면 이름이 필요합니다.')
    name = ALIASES.get(name, name)
    if name not in dict(SCENES):
        raise ActionError('INVALID_SCENE', '알 수 없는 장면: ' + name, {'allowed': list(dict(SCENES))})
    return name


def action_schema():
    fields = {}
    for key, value in DEFAULTS.items():
        field = {'type': 'boolean' if type(value) is bool else 'integer' if type(value) is int else 'number' if isinstance(value, float) else 'string', 'default': value}
        if key in RANGES:
            field.update(minimum=RANGES[key][0], maximum=RANGES[key][1])
        if key.endswith('_color'):
            field['pattern'] = '^#[0-9a-fA-F]{6}$'
        if key in ('background', 'overlay'):
            field['description'] = 'game 폴더 안의 PNG/JPG/WEBP 상대 경로. 빈 문자열로 해제.'
        if key == 'fit':
            field['enum'] = ['cover', 'contain']
        fields[key] = field
    scene = {'type': 'string', 'enum': list(dict(SCENES)) + list(ALIASES)}
    def operation(op, properties, required):
        return {'type': 'object', 'additionalProperties': False,
                'properties': dict(op={'const': op}, **properties), 'required': ['op'] + required}
    operations = [
        operation('set', {'scene': scene, 'values': {'type': 'object', 'properties': fields, 'additionalProperties': False, 'minProperties': 1}}, ['scene', 'values']),
        operation('preset', {'scene': scene, 'name': {'enum': list(PRESET_NAMES)}}, ['scene', 'name']),
        operation('reset', {'scene': scene}, ['scene']),
        operation('copy', {'source': scene, 'targets': {'type': 'array', 'items': scene, 'minItems': 1, 'maxItems': 7}, 'preserve_images': {'type': 'boolean', 'default': True}}, ['source', 'targets'])
    ]
    return {'title': 'MIA Screen Director action request', 'type': 'object', 'additionalProperties': False,
            'properties': {'schema': {'const': 'mia.screen-actions'}, 'version': {'const': 1},
                'request_id': {'type': 'string', 'minLength': 1, 'maxLength': 128},
                'base_revision': {'type': 'string', 'description': 'inspect의 revision. 없으면 현재 상태에 적용.'},
                'dry_run': {'type': 'boolean', 'default': False},
                'commands': {'type': 'array', 'minItems': 1, 'maxItems': 100, 'items': {'oneOf': operations}}},
            'required': ['schema', 'version', 'commands'],
            'x-mia': {'scenes': dict(SCENES), 'aliases': ALIASES, 'reference_resolution': [1280, 720],
                'geometry': ['dialogue_x + dialogue_w <= 1', 'dialogue_y + dialogue_h <= 1'],
                'coordinates': '위치는 0~1의 화면 비율. 크기와 여백은 기준 해상도 px.',
                'operations': '한 요청 전체를 검증한 뒤 한 번에 반영. 실패하면 변경 없음.'}}


def _keys(obj, allowed, required=()):
    if not isinstance(obj, dict):
        raise ActionError('INVALID_REQUEST', 'JSON 객체가 필요합니다.')
    missing, unknown = set(required) - obj.keys(), obj.keys() - set(allowed)
    if missing or unknown:
        raise ActionError('INVALID_KEYS', '필수/알 수 없는 속성을 확인하세요.',
                          {'missing': sorted(missing), 'unknown': sorted(unknown)})


class DirectorAI:
    def __init__(self, model, images=None):
        self.model = model
        self.images = images  # callable, collection, or None when the caller has no asset inventory
        self.receipts = OrderedDict()

    def image_list(self):
        value = self.images() if callable(self.images) else self.images
        return sorted(value) if value is not None else None

    def inspect(self, scene=None):
        document = copy.deepcopy(self.model.document)
        selected = scene_id(scene) if scene is not None else self.model.selected
        return {'ok': True, 'schema': 'mia.screen-state', 'version': 1,
                'revision': revision(document), 'selected_scene': selected, 'scene_names': dict(SCENES),
                'settings': document['scenes'][selected], 'document': document,
                'available_images': self.image_list(), 'persisted': False}

    def apply(self, request):
        try:
            return self._apply(request)
        except (ActionError, ValueError, TypeError) as exc:
            return {'ok': False, 'error': {'code': getattr(exc, 'code', 'INVALID_VALUE'),
                    'message': str(exc), 'details': getattr(exc, 'details', {})},
                    'revision': revision(self.model.document), 'applied': False}

    def _apply(self, request):
        _keys(request, ('schema', 'version', 'commands', 'dry_run', 'base_revision', 'request_id'), ('schema', 'version', 'commands'))
        if request['schema'] != 'mia.screen-actions' or type(request['version']) is not int or request['version'] != 1:
            raise ActionError('INVALID_VERSION', 'mia.screen-actions / version 1이 필요합니다.')
        if type(request.get('dry_run', False)) is not bool:
            raise ActionError('INVALID_VALUE', 'dry_run은 true 또는 false여야 합니다.')
        if 'base_revision' in request and not isinstance(request['base_revision'], str):
            raise ActionError('INVALID_VALUE', 'base_revision은 문자열이어야 합니다.')
        rid = request.get('request_id')
        if 'request_id' in request and (not isinstance(rid, str) or not 1 <= len(rid) <= 128):
            raise ActionError('INVALID_VALUE', 'request_id는 1~128자 문자열이어야 합니다.')
        fingerprint = canonical(request)
        if rid in self.receipts:
            old, receipt = self.receipts[rid]
            if old != fingerprint:
                raise ActionError('REQUEST_ID_CONFLICT', '같은 request_id에 다른 명령을 사용할 수 없습니다.')
            return dict(copy.deepcopy(receipt), replayed=True)
        base = revision(self.model.document)
        if request.get('base_revision', base) != base:
            raise ActionError('REVISION_CONFLICT', '조회 이후 화면이 바뀌었습니다. 다시 inspect하세요.', {'current_revision': base})
        commands = request['commands']
        if not isinstance(commands, list) or not 1 <= len(commands) <= 100:
            raise ActionError('INVALID_COMMANDS', 'commands에는 1~100개의 명령이 필요합니다.')
        candidate = copy.deepcopy(self.model.document)
        for index, command in enumerate(commands):
            try:
                if not isinstance(command, dict):
                    raise ActionError('INVALID_COMMAND', '명령은 JSON 객체여야 합니다.')
                op = command.get('op')
                if op == 'set':
                    _keys(command, ('op', 'scene', 'values'), ('op', 'scene', 'values'))
                    scene = scene_id(command['scene'])
                    values = command['values']
                    if not isinstance(values, dict) or not values:
                        raise ActionError('INVALID_VALUE', 'values에는 수정할 속성이 필요합니다.')
                    _keys(values, DEFAULTS)
                    for key, value in values.items():
                        if key in RANGES:
                            low, high = RANGES[key]
                            if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
                                raise ActionError('OUT_OF_RANGE', key + '의 허용 범위를 벗어났습니다.', {'minimum': low, 'maximum': high})
                            if type(DEFAULTS[key]) is int and not float(value).is_integer():
                                raise ActionError('INVALID_VALUE', key + '에는 정수가 필요합니다.')
                    candidate['scenes'][scene].update(values)
                elif op == 'preset':
                    _keys(command, ('op', 'scene', 'name'), ('op', 'scene', 'name'))
                    scene = scene_id(command['scene'])
                    if command['name'] not in PRESET_NAMES:
                        raise ActionError('INVALID_PRESET', '지원 프리셋: ' + ', '.join(PRESET_NAMES))
                    temporary = DirectorDocument(candidate)
                    temporary.selected = scene
                    temporary.preset(command['name'])
                    candidate['scenes'][scene] = copy.deepcopy(temporary.settings)
                elif op == 'reset':
                    _keys(command, ('op', 'scene'), ('op', 'scene'))
                    candidate['scenes'][scene_id(command['scene'])] = copy.deepcopy(DEFAULTS)
                elif op == 'copy':
                    _keys(command, ('op', 'source', 'targets', 'preserve_images'), ('op', 'source', 'targets'))
                    source = scene_id(command['source'])
                    targets = command['targets']
                    preserve = command.get('preserve_images', True)
                    if not isinstance(targets, list) or not 1 <= len(targets) <= 7 or type(preserve) is not bool:
                        raise ActionError('INVALID_VALUE', 'targets는 1~7개 장면, preserve_images는 true/false여야 합니다.')
                    for name in targets:
                        target = scene_id(name)
                        old = candidate['scenes'][target]
                        candidate['scenes'][target] = copy.deepcopy(candidate['scenes'][source])
                        if preserve:
                            for key in ('background', 'overlay'):
                                candidate['scenes'][target][key] = old[key]
                else:
                    raise ActionError('INVALID_OPERATION', '지원 op: set, preset, reset, copy')
            except ActionError as exc:
                exc.details['command_index'] = index
                raise
        for scene, settings in candidate['scenes'].items():
            if settings['dialogue_x'] + settings['dialogue_w'] > 1.00000001 or settings['dialogue_y'] + settings['dialogue_h'] > 1.00000001:
                raise ActionError('INVALID_GEOMETRY', '대사창이 화면 밖으로 나갑니다.', {'scene': scene, 'hint': 'x + w <= 1, y + h <= 1'})
        candidate = normalize_document(candidate)
        changes = [{'scene': scene, 'field': key, 'before': self.model.document['scenes'][scene][key], 'after': value}
                   for scene, settings in candidate['scenes'].items() for key, value in settings.items()
                   if value != self.model.document['scenes'][scene][key]]
        warnings, images = [], self.image_list()
        if images is not None:
            for scene, settings in candidate['scenes'].items():
                for key in ('background', 'overlay'):
                    if settings[key] and settings[key] not in images:
                        warnings.append({'code': 'IMAGE_NOT_CONNECTED', 'scene': scene, 'field': key, 'path': settings[key]})
        dry = request.get('dry_run', False)
        if changes and not dry:
            self.model.load(candidate)  # one undo checkpoint for the entire batch
        receipt = {'ok': True, 'schema': 'mia.screen-result', 'version': 1,
                   'request_id': rid, 'applied': bool(changes and not dry), 'dry_run': dry,
                   'base_revision': base, 'revision': revision(candidate), 'changes': changes,
                   'warnings': warnings, 'document': candidate, 'persisted': False, 'replayed': False}
        if rid is not None and not dry:
            self.receipts[rid] = (fingerprint, copy.deepcopy(receipt))
            while len(self.receipts) > 64:
                self.receipts.popitem(last=False)
        return receipt
