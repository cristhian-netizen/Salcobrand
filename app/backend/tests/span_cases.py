"""Consecutive physical shelves: authorization, adjacency, snapshots and planogram coverage."""
from unittest.mock import patch


class SpanCases:
    def span_fixture(self):
        admin=self.client('admin');product=self.create_product();admin.get('/api/admin/stores');shelf=self.create_type()
        state=admin.put(f"/api/admin/stores/L128/shelf-assignments/{shelf['id']}",json={'quantity':4,'version':0}).json()
        units=sorted(state['instances'],key=lambda i:i['number'])
        store=next(s for s in admin.get('/api/admin/stores').json() if s['code']=='L128')
        fields={**self.store_payload()};fields.pop('code')
        edits=[{'id':unit['id'],'version':unit['version'],'type_id':unit['type_id'],'label':f'Libre {i+1}',
                'location':'Pasillo central' if i<3 else 'Junto a cajas','location_position':i+1 if i<3 else 1,
                'category':product['category'],'subcategories':[product['subcategory']]} for i,unit in enumerate(units)]
        response=admin.patch('/api/admin/stores/L128',json={**fields,'version':store['version'],'instances':edits})
        self.assertEqual(response.status_code,200,response.text)
        state=admin.get('/api/admin/infrastructure?store_code=L128').json()
        units=sorted(state['instances'],key=lambda i:i['number'])
        return admin,product,shelf,units,fields,response.json()['version']

    def span_post(self,units,product,key='span-test-request-00001',preferred=None,username='replenisher'):
        body={'by_type':'true','category':product['category'],'subcategories':[product['subcategory']],
              'shelf_point_ids':[unit['point_id'] for unit in units]}
        if preferred:body['reference_plan_id']=preferred
        return self.client(username).post('/api/points/'+units[0]['point_id']+'/analysis-jobs',data=body,
                                         files={'images':('synthetic.jpg',b'synthetic','image/jpeg')},headers={'Idempotency-Key':key})

    def test_span_records_width_members_and_preserves_idempotency_and_history(self):
        admin,product,shelf,units,fields,version=self.span_fixture()
        result=self.span_post(units[:3],product)
        self.assertEqual(result.status_code,202,result.text)
        job=self.db.get_job(result.json()['job_id']);context=job['payload']['infrastructure']
        self.assertTrue(job['point_id'].startswith('SB-SPAN-'))
        self.assertEqual(job['payload']['linear_meters'],3.6)
        self.assertEqual(context['shelf_count'],3)
        self.assertEqual(context['depths'],[35,40])
        self.assertEqual([m['point_id'] for m in context['members']],[i['point_id'] for i in units[:3]])
        self.assertEqual(self.span_post(units[:3],product).json()['job_id'],job['job_id'])
        self.assertEqual(self.span_post(units[1:3],product).status_code,409)
        self.jobs._dispatch.assert_called_once()
        reading=self.db.add_reading(job['point_id'],self.analysis,[],linear_meters=3.6,captured_by='replenisher',capture_context=context)
        self.db.finish_job(job['job_id'],'done',reading_id=reading['id'])
        edit={'id':units[0]['id'],'version':units[0]['version'],'type_id':shelf['id'],'label':'Otro nombre','location':'Otro pasillo','location_position':1}
        changed=admin.patch('/api/admin/stores/L128',json={**fields,'version':version,'instances':[edit]})
        self.assertEqual(changed.status_code,200,changed.text)
        self.assertEqual(self.db.get_reading(reading['id'])['infrastructure']['members'][0]['label'],'Libre 1')
        summary=self.client('replenisher').get('/api/summary').json()
        self.assertFalse(next(p for p in summary['points'] if p['id']==job['point_id'])['can_capture'])
        state=admin.get('/api/admin/infrastructure?store_code=L128').json()
        self.assertNotIn(job['point_id'],[p['id'] for p in state['unlinked_points']])
        self.assertEqual(self.client('analyst').post('/api/readings/'+str(reading['id'])+'/move',json={'point_id':units[0]['point_id']}).status_code,409)

    def test_span_rejects_gaps_separate_locations_wrong_classification_and_scope(self):
        admin,product,shelf,units,fields,version=self.span_fixture()
        for index,chosen in enumerate(([units[0],units[2]],[units[0],units[3]],[units[1],units[0]],[units[0],units[0]])):
            result=self.span_post(chosen,product,key=f'invalid-span-request-{index:04d}')
            self.assertEqual(result.status_code,409 if index<3 else 400,result.text)
        result=self.span_post(units[:3],{**product,'category':'Otra','subcategory':'No existe'},key='invalid-classification-01')
        self.assertEqual(result.status_code,400,result.text)
        for user in ('admin','viewer'):
            self.assertEqual(self.span_post(units[:3],product,username=user,key='role-span-test-'+user).status_code,403)
        self.assertEqual(self.span_post([units[0],{'point_id':'point-c'}],product,key='foreign-span-request-0001').status_code,403)
        self.jobs._dispatch.assert_not_called()
        duplicate={'id':units[1]['id'],'version':units[1]['version'],'type_id':shelf['id'],'label':'Nombre','location':'PASILLO CENTRAL','location_position':1}
        result=admin.patch('/api/admin/stores/L128',json={**fields,'version':version,'instances':[duplicate]})
        self.assertEqual(result.status_code,409,result.text)
        # Swapping positions in the same transaction is valid.
        edits=[{'id':u['id'],'version':u['version'],'type_id':shelf['id'],'label':u['label'],'location':'Pasillo central','location_position':2-i} for i,u in enumerate(units[:2])]
        self.assertEqual(admin.patch('/api/admin/stores/L128',json={**fields,'version':version,'instances':edits}).status_code,200)

    def test_span_pending_member_and_geometry_changes_are_blocked(self):
        admin,product,shelf,units,fields,version=self.span_fixture()
        result=self.span_post(units[:3],product);self.assertEqual(result.status_code,202,result.text)
        self.assertEqual(self.span_post(units[1:3],product,key='overlapping-span-request-01').status_code,409)
        with patch.object(self.core,'remote_enabled',return_value=True):
            response=self.client('analyst').post('/api/points/'+units[1]['point_id']+'/analysis-jobs',data={'by_type':'true'},files={'images':('x.jpg',b'x','image/jpeg')},headers={'Idempotency-Key':'single-overlap-request-001'})
        self.assertEqual(response.status_code,409,response.text)
        edit={'id':units[0]['id'],'version':units[0]['version'],'type_id':shelf['id'],'label':'Libre','location':'Cambio','location_position':1}
        self.assertEqual(admin.patch('/api/admin/stores/L128',json={**fields,'version':version,'instances':[edit]}).status_code,409)
        self.db.finish_job(result.json()['job_id'],'failed',error='isolated')
        second=admin.post('/api/admin/shelf-types',json={'name':'Diferente','width_cm':90,'depths':[10]}).json()
        edit.update(type_id=second['id'],location='Pasillo central')
        self.assertEqual(admin.patch('/api/admin/stores/L128',json={**fields,'version':version,'instances':[edit]}).status_code,200)
        self.assertEqual(self.span_post(units[:3],product,key='different-depth-span-001').status_code,409)

    def test_plan_coverage_allows_single_and_triple_without_false_comparison(self):
        admin,product,shelf,units,fields,version=self.span_fixture()
        plans=[]
        for count in (1,3):
            body={**self.plan_fields(product),'name':f'Referencia {count}','store_code':None,'category':product['category'],'subcategories':[product['subcategory']],'shelf_count':count}
            result=admin.post('/api/admin/catalog/planograms',json=body)
            self.assertEqual(result.status_code,201,result.text);plans.append(result.json())
            assigned=self.assignment(plans[-1],['L128'])
            self.assertEqual(assigned.status_code,200,assigned.text)
        self.assertEqual(admin.get('/api/admin/catalog/planograms/'+plans[0]['id']).json()['assigned_store_codes'],['L128'])
        query=[('store','L128'),('category',product['category']),('subcategories',product['subcategory']),('shelf_count',3)]
        preview=self.client('replenisher').get('/api/capture/planograms',params=query)
        self.assertEqual([p['id'] for p in preview.json()],[plans[1]['id']])
        bad=self.span_post(units[:3],product,key='wrong-plan-span-request-001',preferred=plans[0]['id'])
        self.assertEqual(bad.status_code,409,bad.text)
        result=self.span_post(units[:3],product,key='no-plan-span-request-0001')
        self.assertEqual(result.status_code,202,result.text)
        job=self.db.get_job(result.json()['job_id']);self.assertIsNone(job['payload']['planogram_id'])
        self.db.finish_job(job['job_id'],'failed',error='isolated')
        result=self.span_post(units[:3],product,key='matching-plan-span-00001',preferred=plans[1]['id'])
        self.assertEqual(result.status_code,202,result.text)
        job=self.db.get_job(result.json()['job_id'])
        self.assertEqual(job['payload']['plan_snapshot']['shelf_count'],3)
        self.assertEqual(job['payload']['planogram_id'],plans[1]['id'])
