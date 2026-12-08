"""Scene validation and non-destructive migration of saved studio settings."""
import copy


def merge_overrides(base, saved, previous=None, normalize=None):
    merged = copy.deepcopy(base)
    migrating = saved.get('revision', 1) < base.get('revision', 1) and previous is not None
    for name, definition in saved.get('cues', {}).items():
        if migrating and name in previous['cues'] and name in merged['cues']:
            old = normalize(name, previous['cues'][name])
            user = normalize(name, definition)
            changes = {k: v for k, v in user.items() if old[k] != v}
            updated = normalize(name, merged['cues'][name])
            updated.update(changes)
            merged['cues'][name] = updated
        else:
            merged['cues'][name] = copy.deepcopy(definition)
    for name, profile in saved.get('scenes', {}).items():
        if migrating and name in previous.get('scenes', {}) and name in merged.get('scenes', {}):
            old = previous['scenes'][name]
            changes = {k: v for k, v in profile.items() if old.get(k) != v}
            merged['scenes'][name].update(copy.deepcopy(changes))
        else:
            merged.setdefault('scenes', {})[name] = copy.deepcopy(profile)
    return merged
