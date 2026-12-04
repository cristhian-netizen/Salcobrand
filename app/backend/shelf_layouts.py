"""A distribution reserves actual physical shelves from a PDV's inventory."""
import json
from collections import Counter, defaultdict

from infrastructure import ManagementError, _check_version, _edit_instance, _normalize, _row, _set_quantity, _text
from product_classification import selection, validate
from shelf_spans import check_pending, validate_layout


def prepare(conn, store, layouts, inventory, assignments):
    existing = {r['id']:dict(r) for r in conn.execute('SELECT * FROM management_instances WHERE store_code=? AND active=1', (store,)).fetchall()}
    supplied = {item['id']:item['version'] for item in inventory or []}
    if inventory is None or len(supplied)!=len(inventory) or set(supplied)!=set(existing):
        raise ManagementError('La distribución de góndolas cambió. Actualiza el PDV antes de guardar.',409)
    for iid, row in existing.items():
        _check_version(row, supplied[iid])
    capacities = {r['type_id']:r['quantity'] for r in conn.execute('SELECT * FROM management_assignments WHERE store_code=?',(store,)).fetchall()}
    capacities.update({item['type_id']:item['quantity'] for item in assignments or []})
    required, seen, cleaned = Counter(), set(), []
    for item in layouts:
        count = item['count']
        if type(count) is not int or not 0 <= count <= 10000:
            raise ManagementError('Góndolas consecutivas debe ser una cantidad entera entre 1 y 10000.')
        shelf = _row(conn,'management_shelf_types','id',item['type_id'])
        members = item.get('members') or []
        if len(set(members))!=len(members) or seen.intersection(members) or any(i not in existing for i in members):
            raise ManagementError('Hay góndolas repetidas o ajenas al PDV en la distribución.',409)
        seen.update(members)
        if not count:
            cleaned.append({**item,'count':0})
            continue
        location = _text(item.get('location',''),'Ubicación / conjunto',120)
        if count>1 and not location:
            raise ManagementError('Indica una ubicación para distribuir varias góndolas consecutivas.')
        classification = selection(item.get('category',''),subcategories=item.get('subcategories') or [])
        validate(classification,conn)
        if not item.get('label','').strip() and not location and not classification:
            raise ManagementError('Indica un nombre, una ubicación o una clasificación para la distribución.')
        required[shelf['id']] += count
        cleaned.append({**item,'label':_text(item.get('label',''),'Nombre de góndola en este PDV',120),
                        'location':location,'classification':classification})
    for tid, count in required.items():
        available = capacities.get(tid,0)
        if count>available:
            shelf=_row(conn,'management_shelf_types','id',tid)
            raise ManagementError(f"Se requieren {count} góndolas {shelf['name']}, pero el PDV tiene {available}. Aumenta la cantidad disponible de ese tipo o reduce las góndolas consecutivas de las distribuciones.",409)
    configured={iid for iid,row in existing.items() if row['label'] or row['location'] or json.loads(row.get('classification_json') or '{}').get('category')}
    unchanged=seen==configured
    for item in cleaned:
        if item['count']!=len(item.get('members',[])) or not item['count']:
            unchanged=False;continue
        for iid in item['members']:
            row=existing[iid];classification=json.loads(row.get('classification_json') or '{}')
            if row['type_id']!=item['type_id'] or row['label']!=item['label'] or row['location']!=item['location'] or classification.get('category','')!=item['classification'].get('category','') or set(classification.get('subcategories',[]))!=set(item['classification'].get('subcategories',[])):
                unchanged=False
    return existing, capacities, cleaned, unchanged


def apply(conn, store, prepared, actor):
    existing, capacities, layouts, unchanged = prepared
    retained = set()
    # Keep the identity of each distribution's existing members, even when its type changes.
    for item in layouts:
        keep = item.get('members',[])[:item['count']]
        item['allocated'] = list(keep)
        retained.update(keep)
        for iid in keep:
            before=_row(conn,'management_instances','id',iid,lock=True)
            if before['type_id']!=item['type_id']:
                _edit_instance(conn,before,{'version':before['version'],'type_id':item['type_id']},actor)
    for tid, quantity in capacities.items():
        previous=conn.execute('SELECT * FROM management_assignments WHERE store_code=? AND type_id=?',(store,tid)).fetchone()
        current=previous['quantity'] if previous else 0
        if quantity!=current:
            if quantity<current:
                check_pending(conn,[r['point_id'] for r in conn.execute('SELECT point_id FROM management_instances WHERE store_code=? AND type_id=? AND active=1',(store,tid)).fetchall()])
            _set_quantity(conn,store,tid,quantity,previous['version'] if previous else 0,actor,keep_ids=retained)
    active={r['id']:dict(r) for r in conn.execute('SELECT * FROM management_instances WHERE store_code=? AND active=1 ORDER BY number',(store,)).fetchall()}
    if not retained<=set(active):
        raise ManagementError('Las cantidades desactivan góndolas que pertenecen a una distribución. Revisa las cantidades.',409)
    free=defaultdict(list)
    for iid,row in active.items():
        if iid not in retained:free[row['type_id']].append(iid)
    for item in layouts:
        missing=item['count']-len(item['allocated'])
        pool=free[item['type_id']]
        if missing>len(pool):
            raise ManagementError('No quedan suficientes góndolas físicas para la distribución.',409)
        item['allocated'].extend(pool[:missing]);del pool[:missing]
    positions=Counter()
    used=set()
    for item in layouts:
        for iid in item['allocated']:
            used.add(iid)
            position=None
            if unchanged:
                position=existing[iid]['location_position']
            elif item['location']:
                key=_normalize(item['location'])
                positions[key]+=1;position=positions[key]
            desired={'type_id':item['type_id'],'label':item['label'],'location':item['location'],
                     'location_position':position,**item['classification']}
            desired.setdefault('category','');desired.setdefault('subcategories',[])
            update(conn,iid,desired,actor)
    for iid in set(active)-used:
        update(conn,iid,{'type_id':active[iid]['type_id'],'label':'','location':'','location_position':None,'category':'','subcategories':[]},actor)
    validate_layout(conn,store)


def update(conn,iid,desired,actor):
    before=_row(conn,'management_instances','id',iid,lock=True)
    classification=json.loads(before.get('classification_json') or '{}')
    same=all(before.get(k)==desired[k] for k in ('type_id','label','location','location_position'))
    same=same and classification.get('category','')==desired['category'] and set(classification.get('subcategories',[]))==set(desired['subcategories'])
    if not same:
        _edit_instance(conn,before,{'version':before['version'],**desired},actor)
