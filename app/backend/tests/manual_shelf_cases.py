"""Unknown manual shelf -> assigned analyst review -> admin incorporation, without model calls."""
import json
from concurrent.futures import ThreadPoolExecutor

class ManualShelfCases:
    def discovery_fixture(self,count=1):
        admin=self.client('admin');admin.get('/api/admin/stores');product=self.create_product()
        context={'captureMode':'manual','manual_unregistered':True,'manual_description':'Desodorantes junto a cajas',
                 'shelf_count':count,'manual_width_per_shelf_cm':120,'manualWidthCm':120*count,'width_cm':120*count,
                 'depths':[30,40],'levels':2,'category':product['category'],'subcategories':[product['subcategory']]}
        point='SB-MANUAL-qa-discovery'
        self.db.create_point(point,'Manual original',store_id='L128')
        reading=self.db.add_reading(point,self.analysis,['original.jpg'],captured_by='replenisher',capture_context=context)
        return admin,reading,context

    def discovery_payload(self,row,**changes):
        return {'review_version':1,'label':'Desodorantes junto a cajas','location':'Frente a cajas','store_codes':['L128','L129'],
                'new_type':{'name':'Nuevo descubierto','width_cm':120.0,'height_cm':180.0,'depths':[30.0,40.0]},**changes}

    def approve_discovery(self,row,status='Aprobado',version=0):
        response=self.client('analyst').patch('/api/readings/'+str(row['id'])+'/review',json={'status':status,'note':'Revisado','version':version})
        self.assertEqual(response.status_code,200,response.text)

    def test_discovery_alerts_are_review_gated_and_assigned_to_all_pdv_analysts(self):
        admin,row,context=self.discovery_fixture()
        for role in ('replenisher','viewer','admin'):
            self.assertEqual(self.client(role).get('/api/manual-shelves').json(),[])
        self.assertEqual(self.client(None).get('/api/manual-shelves').status_code,401)
        for role in ('analyst','legacy-supervisor'):
            self.assertEqual([r['id'] for r in self.client(role).get('/api/manual-shelves').json()],[row['id']])
        with self.db.get_conn() as conn:conn.execute("UPDATE users SET store_ids_json='[\"L129\"]' WHERE username='legacy-supervisor'")
        self.assertEqual(self.client('legacy-supervisor').get('/api/manual-shelves').json(),[])
        self.approve_discovery(row,'Rechazado')
        self.assertEqual(admin.get('/api/manual-shelves').json(),[])
        self.assertEqual(self.client('analyst').get('/api/manual-shelves').json(),[])
        self.approve_discovery(row,version=1)
        alert=admin.get('/api/manual-shelves').json()[0]
        self.assertEqual(alert['description'],context['manual_description']);self.assertEqual(alert['depths'],[30,40])
        self.assertEqual(alert['captured_by'],'replenisher');self.assertEqual(alert['review_version'],2)
        self.assertEqual(self.client('analyst').get('/api/manual-shelves').json(),[])

    def test_discovery_incorporation_assigns_multiple_pdvs_and_links_reading_preserving_evidence(self):
        admin,row,context=self.discovery_fixture(count=3);self.approve_discovery(row)
        original=self.db.get_reading(row['id'])
        response=admin.post('/api/manual-shelves/'+str(row['id'])+'/incorporate',json=self.discovery_payload(row))
        self.assertEqual(response.status_code,200,response.text);registration=response.json()
        state=admin.get('/api/admin/infrastructure').json()
        for store in ('L128','L129'):
            units=[i for i in state['instances'] if i['store_code']==store]
            self.assertEqual(len(units),3);self.assertEqual({i['label'] for i in units},{'Desodorantes junto a cajas'})
            self.assertEqual(sorted(i['location_position'] for i in units),[1,2,3])
            self.assertEqual([a['quantity'] for a in state['assignments'] if a['store_code']==store],[3])
        updated=self.db.get_reading(row['id'])
        self.assertTrue(updated['point_id'].startswith('SB-SPAN-'))
        self.assertEqual(updated['infrastructure']['registered_shelf']['name'],'Desodorantes junto a cajas')
        for key,value in context.items():self.assertEqual(updated['infrastructure'][key],value)
        for key in ('products','image_urls','created_at','captured_by','standards'):self.assertEqual(updated.get(key),original.get(key))
        self.assertEqual(admin.get('/api/manual-shelves').json(),[])
        self.assertEqual(admin.post('/api/manual-shelves/'+str(row['id'])+'/incorporate',json=self.discovery_payload(row)).status_code,409)
        self.assertEqual(self.client('replenisher').get('/api/readings/'+str(row['id'])).status_code,200)

    def test_discovery_incorporation_permissions_stale_reviews_and_atomic_validation(self):
        admin,row,context=self.discovery_fixture();url='/api/manual-shelves/'+str(row['id'])+'/incorporate';body=self.discovery_payload(row)
        for role in ('analyst','viewer','replenisher'):
            self.assertEqual(self.client(role).post(url,json=body).status_code,403)
        self.assertEqual(admin.post(url,json=body).status_code,409)
        self.approve_discovery(row)
        self.assertEqual(admin.post(url,json={**body,'review_version':2}).status_code,409)
        self.assertEqual(admin.post(url,json={**body,'store_codes':['L129']}).status_code,400)
        self.assertEqual(admin.post(url,json={**body,'store_codes':['L128','missing']}).status_code,404)
        self.assertEqual(admin.post(url,json={**body,'location':' '}).status_code,400)
        self.assertEqual(admin.get('/api/admin/shelf-types').json(),[])
        self.assertEqual(self.db.get_reading(row['id'])['point_id'],row['point_id'])

    def test_discovery_concurrent_incorporations_create_only_one_inventory_addition(self):
        admin,row,context=self.discovery_fixture();self.approve_discovery(row)
        clients=[self.client('admin'),self.client('admin')];url='/api/manual-shelves/'+str(row['id'])+'/incorporate'
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses=list(pool.map(lambda c:c.post(url,json=self.discovery_payload(row)).status_code,clients))
        self.assertEqual(sorted(statuses),[200,409])
        self.assertEqual(len(admin.get('/api/admin/shelf-types').json()),1)
        self.assertEqual(len(admin.get('/api/admin/infrastructure').json()['instances']),2)

    def test_discovery_existing_type_keeps_previous_and_retired_instances_unchanged(self):
        admin,row,context=self.discovery_fixture();shelf=self.create_type()
        assigned=admin.put('/api/admin/stores/L128/shelf-assignments/'+shelf['id'],json={'quantity':2,'version':0}).json()
        old=assigned['instances'];admin.put('/api/admin/stores/L128/shelf-assignments/'+shelf['id'],json={'quantity':1,'version':1}).raise_for_status()
        before=admin.get('/api/admin/infrastructure?store_code=L128').json()['instances']
        self.approve_discovery(row)
        response=admin.post('/api/manual-shelves/'+str(row['id'])+'/incorporate',json=self.discovery_payload(row,type_id=shelf['id'],new_type=None,store_codes=['L128']))
        self.assertEqual(response.status_code,200,response.text)
        after=admin.get('/api/admin/infrastructure?store_code=L128').json()['instances']
        for instance in before:self.assertEqual(next(i for i in after if i['id']==instance['id']),instance)
        self.assertEqual(len(after),3)
        self.assertEqual(self.db.get_reading(row['id'])['point_id'],response.json()['point_ids']['L128'][0])

    def test_discovery_known_manual_reference_is_not_reported_as_unknown(self):
        admin,row,context=self.discovery_fixture()
        context['manual_unregistered']=False
        with self.db.get_conn() as conn:conn.execute('UPDATE readings SET capture_context_json=? WHERE id=?',(json.dumps(context),row['id']))
        self.assertEqual(self.client('analyst').get('/api/manual-shelves').json(),[])
        self.approve_discovery(row)
        self.assertEqual(admin.get('/api/manual-shelves').json(),[])
        self.assertEqual(admin.post('/api/manual-shelves/'+str(row['id'])+'/incorporate',json=self.discovery_payload(row)).status_code,409)
