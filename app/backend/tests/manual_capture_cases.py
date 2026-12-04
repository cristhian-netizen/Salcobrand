"""Manual captures retain independent reference metadata without changing PDV inventory."""
class ManualCaptureCases:
    def manual_send(self, data, key='manual-new-request-0001', store='L128'):
        return self.client('replenisher').post('/api/stores/'+store+'/analysis-jobs',data=data,
            headers={'Idempotency-Key':key},files={'images':('test.jpg',b'synthetic','image/jpeg')})

    def test_new_manual_capture_freezes_type_quantity_description_and_dimensions(self):
        admin,product,shelf,units,_,_=self.span_fixture()
        before=admin.get('/api/admin/infrastructure?store_code=L128').json()
        self.assertIn(shelf['id'],[s['id'] for s in self.client('analyst').get('/api/capture/options').json()['manual_types']])
        fields={'manual_override':'true','manual_count':'3','manual_type_id':shelf['id'],
                'manual_description':'Exhibición junto a cajas','linear_meters':'3.6','levels':'2','depths':['25','45'],
                'category':product['category'],'subcategories':[product['subcategory']]}
        response=self.manual_send(fields);self.assertEqual(response.status_code,202,response.text)
        payload=self.db.get_job(response.json()['job_id'])['payload'];context=payload['infrastructure']
        self.assertEqual(context['shelf_count'],3);self.assertEqual(context['manual_description'],'Exhibición junto a cajas')
        self.assertEqual(context['manual_type']['id'],shelf['id']);self.assertNotIn('photo',context['manual_type'])
        self.assertEqual(context['depths'],[25,45]);self.assertEqual(context['manual_type']['depths'],shelf['depths'])
        self.assertEqual(context['manual_width_per_shelf_cm'],120);self.assertEqual(payload['linear_meters'],3.6)
        self.assertIsNone(payload['planogram_id'])
        self.assertEqual(self.manual_send(fields).json()['job_id'],response.json()['job_id'])
        self.assertEqual(self.manual_send({**fields,'manual_count':'2'}).status_code,409)
        self.assertEqual(self.manual_send({**fields,'manual_description':'Otra exhibición'}).status_code,409)
        after=admin.get('/api/admin/infrastructure?store_code=L128').json()
        for key in ('types','assignments','instances'):self.assertEqual(after[key],before[key])
        self.assertEqual(self.manual_send(fields,key='manual-foreign-store-001',store='L130').status_code,403)

    def test_new_manual_capture_unassigned_type_optional_width_and_invalid_inputs(self):
        admin=self.client('admin');admin.get('/api/admin/stores');shelf=self.create_type()
        options=self.client('replenisher').get('/api/capture/options').json()
        self.assertEqual(options['types'],[]);self.assertEqual(options['manual_types'][0]['id'],shelf['id'])
        fields={'manual_count':'2','manual_description':'Isla promocional','levels':'1','depths':['30'],'manual_type_id':shelf['id']}
        response=self.manual_send(fields);self.assertEqual(response.status_code,202,response.text)
        payload=self.db.get_job(response.json()['job_id'])['payload']
        self.assertIsNone(payload['linear_meters']);self.assertIsNone(payload['infrastructure']['manual_width_per_shelf_cm'])
        for index,bad in enumerate([{'manual_count':'0'},{'manual_count':'31'},{'manual_description':''},
                                    {'manual_type_id':'missing'},{'linear_meters':'31'},{'depths':['0']}]):
            result=self.manual_send({**fields,**bad},key='manual-invalid-value-'+str(index))
            self.assertIn(result.status_code,[400,404,422],result.text)
        with self.db.get_conn() as conn:
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM management_instances').fetchone()[0],0)
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM management_assignments').fetchone()[0],0)
        result=admin.patch('/api/admin/shelf-types/'+shelf['id'],json={**{k:shelf[k] for k in ('name','width_cm','depths','photo','version')},'status':'Inactivo'})
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(self.client('replenisher').get('/api/capture/options').json()['manual_types'],[])
        self.assertEqual(self.manual_send(fields,key='manual-retired-type-0001').status_code,409)

    def test_new_manual_capture_multiple_cannot_attach_to_individual_point(self):
        admin,product,shelf,units,_,_=self.span_fixture()
        fields={'manual_override':'true','manual_count':'3','manual_description':'Exhibición',
                'manual_type_id':shelf['id'],'reference_point_id':units[0]['point_id'],'levels':'2','depths':['30','40']}
        result=self.manual_send(fields);self.assertEqual(result.status_code,400,result.text)
        result=self.manual_send({**fields,'manual_count':'1'},key='manual-individual-safe-01')
        self.assertEqual(result.status_code,202,result.text)
        self.assertEqual(result.json()['point_id'],units[0]['point_id'])

    def test_new_manual_multiple_uses_only_explicit_matching_planogram(self):
        admin,product,shelf,units,_,_=self.span_fixture()
        plans=[]
        for count in (1,3):
            result=admin.post('/api/admin/catalog/planograms',json={**self.plan_fields(product),'name':f'Referencia {count}',
                'store_code':None,'category':product['category'],'subcategories':[product['subcategory']],'shelf_count':count})
            self.assertEqual(result.status_code,201,result.text);plans.append(result.json())
            self.assertEqual(self.assignment(plans[-1],['L128']).status_code,200)
        fields={'manual_override':'true','manual_count':'3','manual_type_id':shelf['id'],'manual_description':'Tres góndolas',
                'category':product['category'],'subcategories':[product['subcategory']],'linear_meters':'3.6','levels':'2','depths':['35','40']}
        response=self.manual_send(fields);self.assertEqual(response.status_code,202,response.text)
        self.assertIsNone(self.db.get_job(response.json()['job_id'])['payload']['planogram_id'])
        bad=self.manual_send({**fields,'reference_plan_id':plans[0]['id']},key='manual-wrong-plan-001')
        self.assertEqual(bad.status_code,409,bad.text)
        good=self.manual_send({**fields,'reference_plan_id':plans[1]['id']},key='manual-right-plan-001')
        self.assertEqual(good.status_code,202,good.text)
        self.assertEqual(self.db.get_job(good.json()['job_id'])['payload']['plan_snapshot']['shelf_count'],3)
