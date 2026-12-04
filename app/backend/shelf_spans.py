"""Physical adjacency belongs to a PDV, never to the shelf type master."""
import hashlib
import json
import db
from infrastructure import ManagementError, _normalize

PREFIX = 'SB-SPAN-'


def validate_layout(conn, store):
    seen = set()
    for row in conn.execute('SELECT location,location_position FROM management_instances WHERE store_code=? AND active=1', (store,)).fetchall():
        location, position = row['location'], row['location_position']
        if not location and position is None:
            continue
        if not location or type(position) is not int or not 1 <= position <= 10000:
            raise ManagementError('Indica ubicación y posición (1–10000) para cada góndola agrupada.')
        key = (_normalize(location), position)
        if key in seen:
            raise ManagementError('Dos góndolas del PDV ocupan la misma posición en una ubicación.', 409)
        seen.add(key)


def context(conn, points, selection, user):
    import infrastructure
    import profiles
    if not 2 <= len(points) <= 30 or len(set(points)) != len(points):
        raise ManagementError('Selecciona entre 2 y 30 góndolas consecutivas sin repetir.')
    members, store = [], None
    for point_id in points:
        point = conn.execute('SELECT store_id FROM points WHERE id=?', (point_id,)).fetchone()
        if not point:
            raise ManagementError('La góndola ya no existe. Actualiza la selección.', 409)
        scope = profiles.store_scope(user)
        if scope is not None and point['store_id'] not in scope:
            raise ManagementError('La góndola está fuera de tus PDV asignados.', 403)
        if store and store != point['store_id']:
            raise ManagementError('Un tramo debe pertenecer al mismo PDV.')
        store = point['store_id']
        item = infrastructure.capture_context(point_id)
        if not item or not item.get('location') or not item.get('location_position'):
            raise ManagementError('Configura ubicación y posición de todas las góndolas del tramo en el PDV.', 409)
        classified = item.get('product_classification') or {}
        subs = selection.get('subcategories') or ([selection['subcategory']] if selection.get('subcategory') else [])
        if not selection.get('category') or not subs or classified.get('category') != selection['category'] or not set(subs) <= set(classified.get('subcategories', [])):
            raise ManagementError('Todas las góndolas del tramo deben compartir la categoría y las subcategorías seleccionadas.', 409)
        if members:
            previous = members[-1]
            if _normalize(item['location']) != _normalize(previous['location']) or item['location_position'] != previous['location_position'] + 1:
                raise ManagementError('Selecciona posiciones consecutivas de una misma ubicación, de izquierda a derecha.', 409)
            if item['depths'] != members[0]['depths']:
                raise ManagementError('Para una captura conjunta los niveles y sus profundidades deben coincidir. Escanea por separado los tipos con medidas distintas.', 409)
        members.append({**item, 'point_id': point_id})
    width = sum(item['width_cm'] for item in members)
    if width > 3000:
        raise ManagementError('El ancho del tramo no puede superar 30 metros.')
    first, last = members[0], members[-1]
    return store, {**selection, 'captureMode': 'consecutive', 'location': first['location'],
                   'start_position': first['location_position'], 'end_position': last['location_position'],
                   'shelf_count': len(members), 'members': members, 'width_cm': width,
                   'depths': first['depths'], 'label': f"{first['location']} · {first['location_position']}–{last['location_position']}",
                   'type_id': first['type_id'] if len({item['type_id'] for item in members}) == 1 else ''}


def point(conn, store, context):
    identity = json.dumps([store, _normalize(context['location']), context['start_position'], context['end_position'], [item['point_id'] for item in context['members']]], separators=(',', ':'))
    point_id = PREFIX + hashlib.sha256(identity.encode()).hexdigest()[:32]
    record = conn.execute('SELECT name FROM management_stores WHERE code=?', (store,)).fetchone()
    name = f"{record['name']} · {context['label']} ({context['shelf_count']} góndolas)"
    conn.execute('INSERT INTO points(id,name,created_at,store_id,gondola_id) VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING',
                 (point_id,name,db.now_iso(),store,context['label']))
    return point_id


def check_pending(conn, point_ids):
    """A joint capture and an individual capture must not overlap while processing."""
    ids = set(point_ids)
    rows = conn.execute("SELECT point_id,payload_json,status FROM api_jobs WHERE status IN ('queued','running','failed')").fetchall()
    for row in rows:
        payload = json.loads(row['payload_json'] or '{}')
        if row['status'] == 'failed' and not (payload.get('remote_submitted') and not payload.get('remote_final_failed')):
            continue
        occupied = {item['point_id'] for item in (payload.get('infrastructure') or {}).get('members', [])} or {row['point_id']}
        if ids & occupied:
            raise ManagementError('Una de las góndolas tiene una captura pendiente. Espera o recupera su resultado antes de continuar.', 409)
