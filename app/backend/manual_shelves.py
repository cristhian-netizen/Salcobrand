"""Review-gated incorporation of manual shelf discoveries; original evidence stays intact."""
import json
import uuid
import db
import profiles
import infrastructure as infra
from infrastructure import ManagementError, _row, _audit, _text


def pending(context,point_id):
    return (context.get('captureMode')=='manual' and not context.get('registered_shelf') and
            (context.get('manual_unregistered') is True or
             ('manual_unregistered' not in context and point_id.startswith('SB-MANUAL-') and context.get('manual_description'))))


def alerts(user,store=''):
    role=profiles.profile_of(user)
    if role not in ('admin','analyst'):return []
    scope=profiles.store_scope(user)
    with db.get_conn() as conn:
        rows=conn.execute("SELECT r.id,r.point_id,r.created_at,r.captured_by,r.capture_context_json,p.store_id,s.name AS store_name,v.status,v.version AS review_version FROM readings r JOIN points p ON p.id=r.point_id LEFT JOIN management_stores s ON s.code=p.store_id LEFT JOIN management_reading_reviews v ON v.reading_id=r.id ORDER BY r.id DESC").fetchall()
    result=[]
    for row in rows:
        if scope is not None and row['store_id'] not in scope:continue
        if store and row['store_id']!=store:continue
        context=json.loads(row['capture_context_json'] or '{}')
        state=row['status'] or 'En revisión'
        if not pending(context,row['point_id']) or state!=('Aprobado' if role=='admin' else 'En revisión'):continue
        result.append({'id':row['id'],'point_id':row['point_id'],'store_id':row['store_id'],'store_name':row['store_name'] or row['store_id'],
            'created_at':row['created_at'],'captured_by':row['captured_by'],'status':state,'review_version':row['review_version'] or 0,
            'description':context.get('manual_description') or context.get('label',''),'count':context.get('shelf_count',1),
            'width_cm':context.get('manual_width_per_shelf_cm'),'depths':context.get('depths',[]),
            'category':context.get('category',''),'subcategories':context.get('subcategories') or ([context['subcategory']] if context.get('subcategory') else [])})
    return result


def incorporate(reading_id,values,actor):
    import catalog_service
    import capture_selection
    import shelf_spans
    with db.get_conn() as conn:
        catalog_service.lock_catalog(conn)
        row=_row(conn,'readings','id',reading_id,lock=True)
        context=json.loads(row['capture_context_json'] or '{}')
        review=conn.execute('SELECT status,version FROM management_reading_reviews WHERE reading_id=?',(reading_id,)).fetchone()
        if not review or review['status']!='Aprobado' or review['version']!=values['review_version']:
            raise ManagementError('La medición debe estar aprobada y su revisión vigente. Actualiza la alerta.',409)
        if context.get('registered_shelf'):raise ManagementError('Esta medición ya fue incorporada.',409)
        if not pending(context,row['point_id']):raise ManagementError('La medición no corresponde a una góndola nueva pendiente de registro.',409)
        origin=_row(conn,'points','id',row['point_id'])['store_id']
        stores=values['store_codes']
        if not stores or len(stores)!=len(set(stores)) or origin not in stores:
            raise ManagementError('Incluye el PDV de la medición una sola vez en los puntos de venta de destino.')
        label=_text(values['label'],'Nombre de góndola en el PDV',120,True)
        location=_text(values.get('location',''),'Ubicación / conjunto',120,True)
        count=context.get('shelf_count',1)
        if type(count) is not int or not 1<=count<=30:raise ManagementError('Cantidad manual inválida.',409)
        classification={k:context[k] for k in ('category','subcategory','subcategories') if k in context}
        capture_selection.validate_selection(classification,conn)
        for code in stores:
            store=_row(conn,'management_stores','code',code,lock=True)
            if store['deleted'] or store['status']!='Activo':raise ManagementError('Activa todos los PDV de destino antes de incorporar.',409)
        if values.get('type_id'):
            shelf=infra._type_public(_row(conn,'management_shelf_types','id',values['type_id'],lock=True))
            if shelf['deleted'] or shelf['status']!='Activo':raise ManagementError('El tipo elegido no está activo.',409)
        elif values.get('new_type'):
            shelf=infra.save_type(values['new_type'],actor,conn=conn)
            if shelf['status']!='Activo':raise ManagementError('El nuevo tipo debe estar activo.')
        else:raise ManagementError('Selecciona un tipo o crea uno nuevo.')
        if shelf['width_cm']*count>3000:raise ManagementError('El ancho del tramo no puede superar 30 metros.')
        origin_members=[];all_members={}
        for code in sorted(stores):
            assignment=conn.execute('SELECT * FROM management_assignments WHERE store_code=? AND type_id=?',(code,shelf['id'])).fetchone()
            old_quantity=assignment['quantity'] if assignment else 0
            if old_quantity+count>10000:raise ManagementError('Máximo 10000 góndolas por tipo y PDV.')
            number=conn.execute('SELECT MAX(number) AS n FROM management_instances WHERE store_code=? AND type_id=?',(code,shelf['id'])).fetchone()['n'] or 0
            added=[]
            for offset in range(1,count+1):
                item={'id':uuid.uuid4().hex,'point_id':'SB-INF-'+uuid.uuid4().hex[:16],'number':number+offset}
                conn.execute('INSERT INTO points(id,name,created_at,store_id,gondola_id) VALUES(?,?,?,?,?)',
                    (item['point_id'],infra.store_name(conn,code)+' · '+label,db.now_iso(),code,shelf['name']+' #'+str(item['number'])))
                conn.execute('INSERT INTO management_instances(id,store_code,type_id,number,point_id,created_at) VALUES(?,?,?,?,?,?)',
                    (item['id'],code,shelf['id'],item['number'],item['point_id'],db.now_iso()))
                added.append(item)
            infra._write_assignment(conn,code,shelf['id'],old_quantity+count,assignment)
            _audit(conn,actor,'assignment.quantity',code,dict(assignment) if assignment else None,{'type_id':shelf['id'],'quantity':old_quantity+count})
            start=conn.execute('SELECT MAX(location_position) AS n FROM management_instances WHERE store_code=? AND location=?',(code,location)).fetchone()['n'] or 0
            if start+count>10000:raise ManagementError('La ubicación supera el límite de posiciones.')
            for index,item in enumerate(added):
                conn.execute('UPDATE management_instances SET label=?,location=?,location_position=?,classification_json=?,version=version+1 WHERE id=?',
                    (label,location,start+index+1,json.dumps(classification,ensure_ascii=False),item['id']))
                conn.execute('UPDATE points SET name=?,gondola_id=? WHERE id=?',(infra.store_name(conn,code)+' · '+label,shelf['name']+' #'+str(item['number']),item['point_id']))
                item.update(label=label,location=location,location_position=start+index+1)
            shelf_spans.validate_layout(conn,code)
            conn.execute('UPDATE management_stores SET version=version+1,updated_at=? WHERE code=?',(db.now_iso(),code))
            all_members[code]=[item['point_id'] for item in added]
            if code==origin:origin_members=added
        target=origin_members[0]['point_id']
        if count>1:
            span={**classification,'location':location,'start_position':origin_members[0]['location_position'],'end_position':origin_members[-1]['location_position'],
                'members':[{'point_id':item['point_id']} for item in origin_members],'label':label,'shelf_count':count}
            target=shelf_spans.point(conn,origin,span)
        registration={'name':label,'location':location,'type_id':shelf['id'],'type_name':shelf['name'],'store_codes':stores,'point_ids':all_members,
                      'original_point_id':row['point_id'],'registered_by':actor,'registered_at':db.now_iso()}
        context.update(registered_shelf=registration,label=label)
        conn.execute('UPDATE readings SET point_id=?,capture_context_json=? WHERE id=?',(target,json.dumps(context,ensure_ascii=False),reading_id))
        _audit(conn,actor,'manual-shelf.incorporate',str(reading_id),{'point_id':row['point_id']},registration)
    return registration
