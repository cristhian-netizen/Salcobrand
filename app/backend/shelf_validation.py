"""Capture-time level evidence and recipient-specific presentation."""
import db
import profiles


def observe(analysis, context, author):
    context = context or {}
    expected = len(context.get('depths') or []) or context.get('levels')
    if type(expected) is not int or expected <= 0:
        return None
    # The engine already aggregates overlapping photos. Never add their counts.
    detected = analysis.get('shelf_levels_detected')
    if type(detected) is not int or detected <= 0:
        detected = None
    user = db.get_user(author) if author else None
    return {'expected': expected, 'detected': detected,
            'status': 'unverified' if detected is None else 'match' if detected == expected else 'mismatch',
            'author_profile': context.get('capturedProfile') or (profiles.profile_of(user) if user else None),
            'shelf_name': context.get('label') or context.get('type_name') or 'Góndola manual'}


def for_user(reading, user):
    if not reading:
        return reading
    result = dict(reading)
    engine = dict(result.get('engine') or {})
    evidence = engine.pop('shelf_level_validation', None)
    result['engine'] = engine or None
    result.pop('level_validation', None)
    if not evidence or evidence.get('status') == 'match':
        return result
    own = reading.get('captured_by') == user.get('username')
    assigned = False
    if evidence.get('author_profile') == 'replenisher' and profiles.profile_of(user) == 'analyst':
        point = db.get_point_meta(reading['point_id'])
        assigned = bool(point and point.get('store_id') in profiles.store_scope(user))
    if own or assigned:
        result['level_validation'] = {k: v for k, v in evidence.items() if k != 'author_profile'}
    return result


def present(value, user):
    """Also handle readings nested in point history and summary responses."""
    if isinstance(value, list):
        return [present(item, user) for item in value]
    if isinstance(value, dict):
        if 'captured_by' in value and 'point_id' in value and 'engine' in value:
            return for_user(value, user)
        return {key: present(item, user) for key, item in value.items()}
    return value
