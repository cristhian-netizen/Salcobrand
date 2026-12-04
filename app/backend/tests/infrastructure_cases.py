"""Management invariants exercised against authenticated routes and a real temporary DB."""
from unittest.mock import patch


class InfrastructureCases:
    def test_old_shelf_schema_upgrade_preserves_existing_rows(self):
        import sqlite3
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'legacy.db'
            with sqlite3.connect(path) as conn:
                conn.execute('CREATE TABLE management_shelf_types (id TEXT PRIMARY KEY,name TEXT NOT NULL,width_cm REAL NOT NULL,'
                             'depths_json TEXT NOT NULL,photo TEXT NOT NULL DEFAULT \'\',status TEXT NOT NULL DEFAULT \'Activo\','
                             'version INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL,updated_at TEXT NOT NULL)')
                conn.execute('CREATE UNIQUE INDEX management_shelf_name_ci ON management_shelf_types(LOWER(name))')
                conn.execute("INSERT INTO management_shelf_types(id,name,width_cm,depths_json,created_at,updated_at) VALUES('old','Anterior',120,'[30,40]','2026-01-01','2026-01-01')")
            conn.close()
            with patch.object(self.db, 'DB_PATH', path):
                self.db.init_db()
                self.db.init_db()
                with self.db.get_conn() as conn:
                    row = dict(conn.execute('SELECT * FROM management_shelf_types').fetchone())
                self.assertEqual((row['id'],row['name'],row['depths_json'],row['version']), ('old','Anterior','[30,40]',1))
                self.assertEqual((row['kind'],row['supplier'],row['height_cm'],row['deleted']), ('Estante','',None,0))

    def test_shelf_kinds_supplier_height_and_photo(self):
        import base64
        import io
        from PIL import Image
        image = io.BytesIO()
        Image.new('RGB', (32, 32), 'teal').save(image, format='PNG')
        photo = 'data:image/png;base64,' + base64.b64encode(image.getvalue()).decode()
        admin = self.client('admin')
        for kind in ('Estante', 'Vin', 'Vitrina'):
            payload = dict(name=kind, kind=kind, supplier='Fabricante QA', width_cm=120,
                           height_cm=None if kind == 'Vitrina' else 180,
                           depths=[30, 40] if kind == 'Estante' else [40], photo=photo)
            response = admin.post('/api/admin/shelf-types', json=payload)
            self.assertEqual(response.status_code, 201, response.text)
            shelf = response.json()
            self.assertEqual((shelf['kind'], shelf['supplier'], shelf['photo']), (kind, 'Fabricante QA', photo))
            legacy_update = {key:shelf[key] for key in ('name', 'width_cm', 'depths', 'photo', 'status', 'version')}
            updated = admin.patch('/api/admin/shelf-types/' + shelf['id'], json=legacy_update).json()
            self.assertEqual((updated['kind'], updated['height_cm'], updated['supplier']),
                             (shelf['kind'], shelf['height_cm'], shelf['supplier']))
        for payload in [dict(kind='Otro', height_cm=180, depths=[30]), dict(kind='Vin', height_cm=180, depths=[30, 40]),
                        dict(kind='Estante', height_cm=None, depths=[30])]:
            response = admin.post('/api/admin/shelf-types', json=dict(name='Inválida', width_cm=120, **payload))
            self.assertEqual(response.status_code, 400, response.text)

    def test_store_assignments_save_atomically_with_its_form(self):
        admin = self.client('admin')
        first = self.create_type()
        second = admin.post('/api/admin/shelf-types', json={'name':'Segundo', 'width_cm':100, 'depths':[30]}).json()
        payload = {**self.store_payload(), 'assignments':[
            {'type_id':first['id'], 'quantity':2, 'version':0},
            {'type_id':second['id'], 'quantity':1, 'version':0}]}
        response = admin.post('/api/admin/stores', json=payload)
        self.assertEqual(response.status_code, 201, response.text)
        code = payload['code']
        state = admin.get('/api/admin/infrastructure?store_code=' + code).json()
        ids = {item['point_id'] for item in state['instances']}
        self.assertEqual(len(ids), 3)
        admin.put(f"/api/admin/stores/{code}/shelf-assignments/{second['id']}", json={'quantity':0,'version':1})
        changed = {**payload, 'name':'Cambio que debe revertirse', 'version':1,
                   'assignments':[{'type_id':first['id'],'quantity':1,'version':1},
                                  {'type_id':second['id'],'quantity':2,'version':1}]}
        changed.pop('code')
        self.assertEqual(admin.patch('/api/admin/stores/' + code, json=changed).status_code, 409)
        store = next(item for item in admin.get('/api/admin/stores').json() if item['code'] == code)
        self.assertEqual((store['name'], store['version']), (payload['name'], 1))
        state = admin.get('/api/admin/infrastructure?store_code=' + code).json()
        self.assertEqual(next(item['quantity'] for item in state['assignments'] if item['type_id'] == first['id']), 2)
        changed['assignments'][1]['version'] = 2
        self.assertEqual(admin.patch('/api/admin/stores/' + code, json=changed).status_code, 200)
        state = admin.get('/api/admin/infrastructure?store_code=' + code).json()
        self.assertTrue(ids.issubset({item['point_id'] for item in state['instances']}))
        failed = {**self.store_payload('ROLLBACK'), 'assignments':[{'type_id':'missing','quantity':1,'version':0}]}
        self.assertEqual(admin.post('/api/admin/stores', json=failed).status_code, 404)
        self.assertNotIn('ROLLBACK', {item['code'] for item in admin.get('/api/admin/stores').json()})

    def test_shelf_delete_retires_assignments_and_preserves_history(self):
        admin = self.client('admin')
        admin.get('/api/admin/stores')
        shelf = self.create_type()
        admin.post('/api/admin/shelf-instances/link-existing', json={
            'store_code':'L128','type_id':shelf['id'],'point_id':'point-a','version':0})
        path = '/api/admin/shelf-types/' + shelf['id']
        for role in (None, 'analyst', 'replenisher', 'viewer'):
            self.assertEqual(self.client(role).delete(path + '?version=1').status_code, 401 if role is None else 403)
        self.assertEqual(admin.delete(path + '?version=2').status_code, 409)
        self.assertEqual(admin.delete(path + '?version=1').status_code, 200)
        self.assertNotIn(shelf['id'], {item['id'] for item in admin.get('/api/admin/shelf-types').json()})
        state = admin.get('/api/admin/infrastructure?store_code=L128').json()
        self.assertEqual(state['assignments'][0]['quantity'], 0)
        self.assertFalse(state['instances'][0]['active'])
        self.assertEqual(state['instances'][0]['point_id'], 'point-a')
        self.assertIsNotNone(self.db.get_reading(self.own['id']))
        self.assertFalse(admin.get('/api/points/point-a').json()['can_capture'])
        self.assertEqual(admin.get('/api/admin/stores/L128/history').json()[0]['action'], 'assignment.type-delete')
        self.assertEqual(admin.put(f"/api/admin/stores/L128/shelf-assignments/{shelf['id']}", json={'quantity':1,'version':2}).status_code, 409)
        replacement = self.create_type()
        self.assertNotEqual(replacement['id'], shelf['id'])
        self.db.init_db()
        self.assertEqual(len(admin.get('/api/admin/shelf-types').json()), 1)

    def store_payload(self, code="QA-001"):
        return dict(code=code, name="Farmacia de prueba", store_type="Farmacia", region="Metropolitana de Santiago",
                    commune="Santiago", address="Dirección ficticia 123", manager="Encargado ficticio", status="Activo")

    def create_type(self):
        response = self.client("admin").post('/api/admin/shelf-types', json=dict(name="Góndola QA", width_cm=120, depths=[35,40]))
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def test_management_permission_matrix_and_store_scope(self):
        for role in (None,"analyst","viewer","replenisher"):
            client=self.client(role)
            for path in ('stores','shelf-types','infrastructure','location-catalog'):
                self.assertEqual(client.get('/api/admin/'+path).status_code,401 if role is None else 403)
            self.assertEqual(client.post('/api/admin/stores',json=self.store_payload()).status_code,401 if role is None else 403)
            self.assertEqual(client.post('/api/admin/shelf-types',json={}).status_code,401 if role is None else 403)
            self.assertEqual(client.put('/api/admin/stores/L128/shelf-assignments/fake',json={'quantity':1,'version':0}).status_code,401 if role is None else 403)
        visible=self.client('replenisher').get('/api/stores').json()
        self.assertEqual({s['code'] for s in visible},{'L128','L129'})
        self.assertNotIn('manager',visible[0])

    def test_store_crud_geography_versions_and_audit(self):
        admin=self.client('admin');payload=self.store_payload()
        bad={**payload,'commune':'Comuna inexistente'}
        self.assertEqual(admin.post('/api/admin/stores',json=bad).status_code,400)
        response=admin.post('/api/admin/stores',json=payload)
        self.assertEqual(response.status_code,201,response.text)
        store=response.json();self.assertEqual(store['version'],1)
        self.assertEqual(admin.post('/api/admin/stores',json={**payload,'code':'qa-001'}).status_code,409)
        update={k:v for k,v in payload.items() if k!='code'};update.update(name='Nombre editado',version=1)
        self.assertEqual(admin.patch('/api/admin/stores/QA-001',json=update).status_code,200)
        self.assertEqual(admin.patch('/api/admin/stores/QA-001',json=update).status_code,409)
        history=admin.get('/api/admin/stores/QA-001/history').json()
        self.assertEqual([h['action'] for h in history],['store.update','store.create'])
        self.assertTrue(all(h['actor']=='admin' for h in history))

    def test_legacy_bootstrap_does_not_change_point_ids_or_fabricate_location(self):
        admin=self.client('admin')
        first=admin.get('/api/admin/stores').json();second=admin.get('/api/admin/stores').json()
        self.assertEqual({s['code'] for s in first},{'L128','L129','L130'})
        self.assertEqual(first,second)
        self.assertTrue(all(s['needs_completion'] and not s['region'] for s in first))
        self.assertEqual(self.db.get_reading(self.own['id'])['point_id'],'point-a')

    def test_quantity_reuses_ids_and_linking_preserves_history(self):
        admin=self.client('admin');admin.get('/api/admin/stores');t=self.create_type()
        path=f"/api/admin/stores/L128/shelf-assignments/{t['id']}"
        initial=admin.put(path,json={'quantity':2,'version':0}).json()
        ids={i['point_id'] for i in initial['instances']}
        self.assertEqual(len(ids),2)
        self.assertEqual(admin.put(path,json={'quantity':1,'version':0}).status_code,409)
        reduced=admin.put(path,json={'quantity':1,'version':1}).json()
        self.assertEqual(sum(i['active'] for i in reduced['instances']),1)
        linked=admin.post('/api/admin/shelf-instances/link-existing',json={'store_code':'L128','type_id':t['id'],'point_id':'point-a','version':2})
        self.assertEqual(linked.status_code,200,linked.text)
        active={i['point_id'] for i in linked.json()['instances'] if i['active']}
        same=admin.put(path,json={'quantity':2,'version':3}).json()
        self.assertEqual(active,{i['point_id'] for i in same['instances'] if i['active']})
        restored=admin.put(path,json={'quantity':3,'version':4}).json()
        self.assertEqual({i['point_id'] for i in restored['instances']},ids|{'point-a'})
        self.assertEqual(self.db.get_reading(self.own['id'])['point_id'],'point-a')
        self.assertEqual(admin.delete('/api/points/point-a').status_code,409)
        self.assertEqual(admin.post('/api/admin/shelf-instances/link-existing',json={'store_code':'L128','type_id':t['id'],'point_id':'point-c','version':5}).status_code,400)
        self.assertEqual(admin.put(path,json={'quantity':True,'version':5}).status_code,422)

    def test_inactive_structures_block_capture_and_keep_history(self):
        admin=self.client('admin');admin.get('/api/admin/stores');t=self.create_type()
        admin.post('/api/admin/shelf-instances/link-existing',json={'store_code':'L128','type_id':t['id'],'point_id':'point-a','version':0})
        self.assertEqual(admin.delete('/api/admin/stores/L128?version=1').status_code,200)
        self.assertIsNotNone(self.db.get_reading(self.own['id']))
        self.assertFalse(self.client('analyst').get('/api/points/point-a').json()['can_capture'])
        response=self.client('analyst').post('/api/points/point-a/analyze',files={'images':('test.jpg',b'test','image/jpeg')})
        self.assertEqual(response.status_code,409)
        self.jobs.enqueue.assert_not_called()
        self.assertNotIn('L128',{s['code'] for s in admin.get('/api/admin/stores').json()})
        restored=admin.post('/api/admin/stores/L128/restore',json={'version':2})
        self.assertEqual(restored.json()['status'],'Inactivo')

    def test_capture_geometry_snapshot_is_immutable(self):
        admin=self.client('admin');admin.get('/api/admin/stores');t=self.create_type()
        admin.post('/api/admin/shelf-instances/link-existing',json={'store_code':'L128','type_id':t['id'],'point_id':'point-a','version':0})
        with patch.object(self.db,'get_job',return_value={'status':'done','reading_id':self.own['id']}):
            r=self.client('replenisher').post('/api/points/point-a/analyze',files={'images':('test.jpg',b'test','image/jpeg')})
        self.assertEqual(r.status_code,200,r.text)
        context=self.jobs.enqueue.call_args.args[2]['infrastructure']
        self.assertEqual(context['depths'],[35,40])
        reading=self.db.add_reading('point-a',self.analysis,[],capture_context=context)
        update={k:t[k] for k in ('name','width_cm','depths','photo','status','version')};update['width_cm']=150
        self.assertEqual(admin.patch('/api/admin/shelf-types/'+t['id'],json=update).status_code,200)
        self.assertEqual(self.db.get_reading(reading['id'])['infrastructure']['width_cm'],120)

    def test_type_validation_and_instance_versions(self):
        admin=self.client('admin');admin.get('/api/admin/stores');t=self.create_type()
        self.assertEqual(admin.post('/api/admin/shelf-types',json={'name':'Bad','width_cm':0,'depths':[30]}).status_code,400)
        self.assertEqual(admin.post('/api/admin/shelf-types',json={'name':'Bad','width_cm':90,'depths':[]}).status_code,400)
        self.assertEqual(admin.post('/api/admin/shelf-types',json={'name':'Bad','width_cm':True,'depths':[30]}).status_code,422)
        self.assertEqual(admin.post('/api/admin/shelf-types',json={'name':'Bad','width_cm':90,'depths':[30],'photo':'data:image/jpeg;base64,ZmFrZQ=='}).status_code,400)
        state=admin.put(f"/api/admin/stores/L128/shelf-assignments/{t['id']}",json={'quantity':1,'version':0}).json()
        instance=state['instances'][0]
        path='/api/admin/shelf-instances/'+instance['id'];body={'version':1,'label':'Pasillo 2','note':'QA'}
        self.assertEqual(admin.patch(path,json=body).status_code,200)
        self.assertEqual(admin.patch(path,json=body).status_code,409)

    def test_inactive_type_and_quantity_block_new_captures(self):
        admin=self.client('admin');admin.get('/api/admin/stores');t=self.create_type()
        link=admin.post('/api/admin/shelf-instances/link-existing',json={'store_code':'L128','type_id':t['id'],'point_id':'point-a','version':0})
        self.assertEqual(link.status_code,200)
        path=f"/api/admin/stores/L128/shelf-assignments/{t['id']}"
        admin.put(path,json={'quantity':0,'version':1})
        self.assertFalse(admin.get('/api/points/point-a').json()['can_capture'])
        self.assertIsNotNone(self.db.get_reading(self.own['id']))
        admin.put(path,json={'quantity':1,'version':2})
        self.assertTrue(admin.get('/api/points/point-a').json()['can_capture'])
        update={k:t[k] for k in ('name','width_cm','depths','photo','status','version')};update['status']='Inactivo'
        self.assertEqual(admin.patch('/api/admin/shelf-types/'+t['id'],json=update).status_code,200)
        self.assertFalse(admin.get('/api/points/point-a').json()['can_capture'])
        self.assertEqual(admin.put(path,json={'quantity':2,'version':3}).status_code,409)

    def test_named_instances_move_type_atomically_preserving_identity_and_snapshots(self):
        admin = self.client('admin')
        admin.get('/api/admin/stores')
        first = self.create_type()
        second = admin.post('/api/admin/shelf-types', json={'name':'G2', 'width_cm':150, 'depths':[40,40,40]}).json()
        state = admin.put(f"/api/admin/stores/L128/shelf-assignments/{first['id']}", json={'quantity':2,'version':0}).json()
        instance = state['instances'][0]
        import infrastructure
        original = infrastructure.capture_context(instance['point_id'])
        historic = self.db.add_reading(instance['point_id'], self.analysis, [], captured_by='replenisher', capture_context=original)
        store = next(item for item in admin.get('/api/admin/stores').json() if item['code']=='L128')
        payload = {**self.store_payload(), 'version':store['version']}
        payload.pop('code')
        payload.update(assignments=[{'type_id':first['id'],'quantity':1,'version':1},{'type_id':second['id'],'quantity':1,'version':0}],
                       instances=[{'id':instance['id'],'type_id':second['id'],'label':'Góndola de desodorantes','version':instance['version']}])
        response = admin.patch('/api/admin/stores/L128', json=payload)
        self.assertEqual(response.status_code,200,response.text)
        state = admin.get('/api/admin/infrastructure?store_code=L128').json()
        moved = next(item for item in state['instances'] if item['id']==instance['id'])
        self.assertEqual((moved['point_id'],moved['type_id'],moved['label'],moved['active']), (instance['point_id'],second['id'],'Góndola de desodorantes',1))
        self.assertEqual({item['type_id']:item['quantity'] for item in state['assignments']}, {first['id']:1, second['id']:1})
        self.assertEqual(self.db.get_reading(historic['id'])['infrastructure'],original)
        context = infrastructure.capture_context(instance['point_id'])
        self.assertEqual((context['width_cm'],context['depths'],context['label']), (150,[40,40,40],'Góndola de desodorantes'))
        self.assertEqual(admin.patch('/api/admin/stores/L128', json=payload).status_code,409)
        self.assertEqual(next(t for t in state['types'] if t['id']==first['id'])['name'],first['name'])

    def test_new_store_instance_names_and_invalid_edits_roll_back(self):
        admin = self.client('admin')
        first = self.create_type()
        payload = {**self.store_payload(), 'assignments':[{'type_id':first['id'],'quantity':2,'version':0}],
                   'new_instances':[{'type_id':first['id'],'index':0,'label':'Desodorantes'},{'type_id':first['id'],'index':1,'label':'Salud sexual'}]}
        response = admin.post('/api/admin/stores',json=payload)
        self.assertEqual(response.status_code,201,response.text)
        state = admin.get('/api/admin/infrastructure?store_code='+payload['code']).json()
        self.assertEqual({i['label'] for i in state['instances']},{'Desodorantes','Salud sexual'})
        # An invalid name slot must roll back the new store and assignments together.
        invalid = {**payload,'code':'NEW-ROLLBACK','new_instances':[{'type_id':first['id'],'index':9,'label':'No existe'}]}
        self.assertEqual(admin.post('/api/admin/stores',json=invalid).status_code,409)
        self.assertNotIn('NEW-ROLLBACK',{s['code'] for s in admin.get('/api/admin/stores').json()})

    def test_level_validation_recipients_and_raw_pre_alignment_evidence(self):
        import shelf_validation
        evidence = shelf_validation.observe({**self.analysis,'shelf_levels_detected':6}, {'depths':[30]*5,'type_name':'G1'}, 'replenisher')
        self.assertEqual((evidence['expected'],evidence['detected'],evidence['status']),(5,6,'mismatch'))
        for author, visible in [('replenisher',{'replenisher','analyst'}),('analyst',{'analyst'})]:
            evidence = shelf_validation.observe({**self.analysis,'shelf_levels_detected':6}, {'depths':[30]*5,'type_name':'G1'}, author)
            # Final stored count can be aligned to five; the warning retains the raw six.
            reading = self.db.add_reading('point-a',{**self.analysis,'shelf_levels_detected':5,'engine':{'shelf_level_validation':evidence}},[],captured_by=author)
            for user in ('admin','viewer','analyst','replenisher','legacy-supervisor'):
                response = self.client(user).get('/api/readings/'+str(reading['id']))
                if response.status_code==403:
                    self.assertNotIn(user,visible)
                    continue
                self.assertEqual(response.status_code,200,response.text)
                data = response.json()
                # legacy-supervisor is another assigned analyst: only sees replenisher alerts.
                allowed = user in visible or (author=='replenisher' and user=='legacy-supervisor')
                self.assertEqual('level_validation' in data,allowed,(author,user))
                self.assertNotIn('shelf_level_validation',data.get('engine') or {})
                if allowed:self.assertEqual(data['level_validation']['detected'],6)
        self.assertEqual(shelf_validation.observe(self.analysis, {'depths':[30]}, 'analyst')['status'],'match')
        self.assertEqual(shelf_validation.observe({}, {'depths':[30]}, 'analyst')['status'],'unverified')
        self.assertIsNone(shelf_validation.observe(self.analysis, {}, 'analyst'))
        from pathlib import Path
        body = (Path(__file__).resolve().parents[1] / 'core.py').read_text(encoding='utf-8')
        self.assertLess(body.index('shelf_validation.observe('),body.index('level_alignment.align('))
        # The same counts in several photos are not added together.
        multiple = shelf_validation.observe({'shelf_levels_detected':6,'engine':{'images':[{'levels':6},{'levels':6}]}}, {'depths':[30]*5}, 'replenisher')
        self.assertEqual(multiple['detected'],6)
        # A foreign PDV never gains an assigned analyst's alert.
        foreign_evidence = shelf_validation.observe({'shelf_levels_detected':6}, {'depths':[30]*5}, 'replenisher')
        private = self.db.add_reading('point-c',{**self.analysis,'engine':{'shelf_level_validation':foreign_evidence}},[],captured_by='replenisher')
        self.assertNotIn('level_validation',shelf_validation.for_user(private,self.db.get_user('analyst')))

    def test_instance_product_classification_is_per_row_and_name_is_free_text(self):
        admin = self.client('admin')
        categories = {'Cuidado personal':['Desodorantes','Higiene'],'Salud':['Bienestar']}
        result = self.configure('categories',{'categories':categories})
        self.assertEqual(result.status_code,200,result.text)
        shelf = self.create_type()
        payload = {**self.store_payload(), 'assignments':[{'type_id':shelf['id'],'quantity':2,'version':0}],
                   'new_instances':[{'type_id':shelf['id'],'index':0,'label':'Pasillo libre 7 / lado A','category':'Cuidado personal','subcategories':['Higiene','Desodorantes']},
                                    {'type_id':shelf['id'],'index':1,'label':'Otra descripción libre','category':'Salud','subcategories':['Bienestar']}]}
        result = admin.post('/api/admin/stores',json=payload)
        self.assertEqual(result.status_code,201,result.text)
        code = payload['code']
        state = admin.get('/api/admin/infrastructure?store_code='+code).json()
        self.assertEqual(state['categories'],categories)
        first,second = sorted(state['instances'],key=lambda i:i['number'])
        self.assertEqual(first['label'],'Pasillo libre 7 / lado A')
        self.assertEqual(first['product_classification'],{'category':'Cuidado personal','subcategories':['Desodorantes','Higiene']})
        self.assertEqual(second['product_classification'],{'category':'Salud','subcategories':['Bienestar']})
        import infrastructure
        context = infrastructure.capture_context(first['point_id'])
        historic = self.db.add_reading(first['point_id'],self.analysis,[],capture_context=context)
        fields = {k:payload[k] for k in ('name','store_type','region','commune','address','manager','status','description') if k in payload}
        version = result.json()['version']
        edit = {'id':first['id'],'version':first['version'],'type_id':shelf['id'],'label':'Nombre sigue libre','category':'Salud','subcategories':['Bienestar']}
        invalid = {**fields,'version':version,'instances':[{**edit,'subcategories':['Desodorantes']}]}
        self.assertEqual(admin.patch('/api/admin/stores/'+code,json=invalid).status_code,400)
        self.assertEqual(admin.get('/api/admin/infrastructure?store_code='+code).json()['instances'][0]['version'],first['version'])
        changed = admin.patch('/api/admin/stores/'+code,json={**fields,'version':version,'instances':[edit]})
        self.assertEqual(changed.status_code,200,changed.text)
        stored = admin.get('/api/admin/infrastructure?store_code='+code).json()['instances']
        row = next(i for i in stored if i['id']==first['id'])
        self.assertEqual(row['product_classification'],{'category':'Salud','subcategories':['Bienestar']})
        self.assertEqual(self.db.get_reading(historic['id'])['infrastructure']['product_classification'],context['product_classification'])
        # An older client that only renames the instance must preserve its classification.
        renamed = admin.patch('/api/admin/stores/'+code,json={**fields,'version':changed.json()['version'],'instances':[{'id':row['id'],'version':row['version'],'type_id':shelf['id'],'label':'Nombre sin automatismos'}]})
        self.assertEqual(renamed.status_code,200,renamed.text)
        row = next(i for i in admin.get('/api/admin/infrastructure?store_code='+code).json()['instances'] if i['id']==first['id'])
        self.assertEqual(row['label'],'Nombre sin automatismos')
        self.assertEqual(row['product_classification'],{'category':'Salud','subcategories':['Bienestar']})
        cleared = admin.patch('/api/admin/stores/'+code,json={**fields,'version':renamed.json()['version'],'instances':[{'id':row['id'],'version':row['version'],'type_id':shelf['id'],'label':row['label'],'category':'','subcategories':[]}]})
        self.assertEqual(cleared.status_code,200,cleared.text)
        self.assertEqual(infrastructure.capture_context(row['point_id'])['product_classification'],{})

    def test_instance_classification_schema_upgrade_preserves_legacy_names(self):
        import sqlite3,tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'legacy.db'
            with sqlite3.connect(path) as conn:
                conn.execute("CREATE TABLE management_instances(id TEXT PRIMARY KEY,store_code TEXT,type_id TEXT,number INTEGER,point_id TEXT,label TEXT,note TEXT,active INTEGER,version INTEGER,created_at TEXT)")
                conn.execute("INSERT INTO management_instances VALUES('legacy','LOCAL','G1',1,'old-point','Nombre libre','',1,7,'2026-01-01')")
            conn.close()
            with patch.object(self.db,'DB_PATH',path):
                self.db.init_db();self.db.init_db()
                with self.db.get_conn() as conn:
                    row=dict(conn.execute("SELECT * FROM management_instances WHERE id='legacy'").fetchone())
                self.assertEqual((row['label'],row['version'],row['classification_json']),('Nombre libre',7,'{}'))
