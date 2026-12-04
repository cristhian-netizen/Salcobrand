from infrastructure import ManagementError


class NamedCaptureCases:
    def named_fixture(self):
        admin,product,shelf,units,body=self.layout_fixture()
        body['assignments'][0]['quantity']=6
        result=admin.patch('/api/admin/stores/L128',json=body)
        self.assertEqual(result.status_code,200,result.text)
        state=admin.get('/api/admin/infrastructure?store_code=L128').json()
        rows=sorted([r for r in state['instances'] if r['label']=='Desodorantes libres'],key=lambda r:r['location_position'])
        return admin,product,rows

    def named_post(self,rows,product,name='Desodorantes libres',key='named-capture-request-01'):
        data={'by_type':'true','distribution_name':name,'category':product['category'],'subcategories':[product['subcategory']]}
        if len(rows)>1:data['shelf_point_ids']=[r['point_id'] for r in rows]
        return self.client('replenisher').post('/api/points/'+rows[0]['point_id']+'/analysis-jobs',data=data,
            files={'images':('synthetic.jpg',b'synthetic','image/jpeg')},headers={'Idempotency-Key':key})

    def test_named_capture_uses_associated_metadata_and_rejects_changed_name_or_classification(self):
        admin,product,rows=self.named_fixture()
        bad=self.named_post(rows,product,name='Otro nombre')
        self.assertEqual(bad.status_code,409,bad.text)
        bad=self.named_post(rows,{**product,'subcategory':'Higiene'},key='named-wrong-classification-01')
        self.assertEqual(bad.status_code,409,bad.text)
        self.jobs._dispatch.assert_not_called()
        good=self.named_post(rows,product,key='named-correct-metadata-01')
        self.assertEqual(good.status_code,202,good.text)
        job=self.db.get_job(good.json()['job_id'])
        self.assertEqual(job['payload']['infrastructure']['distribution_name'],'Desodorantes libres')
        self.assertEqual(job['payload']['infrastructure']['shelf_count'],3)
        self.assertEqual(job['payload']['linear_meters'],3.6)
        self.assertEqual(self.named_post(rows,product,name='Otra',key='named-correct-metadata-01').status_code,409)

    def test_named_individual_capture_and_stale_name_are_checked(self):
        admin,product,rows=self.named_fixture()
        row=rows[0]
        body={'version':row['version'],'label':'Nombre editado','note':row['note']}
        result=admin.patch('/api/admin/shelf-instances/'+row['id'],json=body)
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(self.named_post(rows[:1],product).status_code,409)
        good=self.named_post(rows[:1],product,name='Nombre editado',key='updated-named-capture-01')
        self.assertEqual(good.status_code,202,good.text)

    def test_named_guard_does_not_merge_adjacent_different_names_or_types(self):
        import capture_selection
        classification={'category':'Cuidado','subcategories':['Cremas']}
        def member(name,tid='g1'):
            return {'label':name,'type_id':tid,'product_classification':classification}
        with self.assertRaises(ManagementError):
            capture_selection.validate_named({'members':[member('Nombre'),member('Patrocinio')]},'Nombre',classification)
        with self.assertRaises(ManagementError):
            capture_selection.validate_named({'members':[member('Nombre'),member('Nombre','g2')]},'Nombre',classification)
        capture_selection.validate_named({'members':[member('Nombre'),member('Nombre')]},'Nombre',classification)
