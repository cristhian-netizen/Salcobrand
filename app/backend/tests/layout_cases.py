"""Physical capacity is shared by all distributions of the same shelf type."""
import copy


class LayoutCases:
    def layout_fixture(self):
        admin,product,shelf,units,fields,version=self.span_fixture()
        catalog=self.configuration()['state']['catalog']['categories']
        subs=list(catalog[product['category']])
        if 'Higiene' not in subs:subs.append('Higiene')
        self.assertEqual(self.configure('categories',{'categories':{**catalog,product['category']:subs}}).status_code,200)
        layouts=[{'type_id':shelf['id'],'count':3,'members':[u['id'] for u in units[:3]],'label':'Desodorantes libres','location':'Pasillo','category':product['category'],'subcategories':[product['subcategory']]},
                 {'type_id':shelf['id'],'count':3,'members':[units[3]['id']],'label':'Higiene visible','location':'Junto a cajas','category':product['category'],'subcategories':['Higiene']}]
        assignment=next(a for a in admin.get('/api/admin/infrastructure?store_code=L128').json()['assignments'] if a['type_id']==shelf['id'])
        body={**fields,'version':version,'layouts':layouts,'layout_inventory':[{'id':u['id'],'version':u['version']} for u in units],
              'assignments':[{'type_id':shelf['id'],'quantity':4,'version':assignment['version']}]}
        return admin,product,shelf,units,body

    def test_layout_capacity_rejects_three_plus_three_with_four_and_rolls_back(self):
        admin,product,shelf,units,body=self.layout_fixture()
        before=admin.get('/api/admin/infrastructure?store_code=L128').json()
        result=admin.patch('/api/admin/stores/L128',json={**body,'name':'No debe guardarse'})
        self.assertEqual(result.status_code,409,result.text)
        self.assertIn('Se requieren 6 góndolas',result.json()['detail']);self.assertIn('tiene 4',result.json()['detail'])
        after=admin.get('/api/admin/infrastructure?store_code=L128').json()
        self.assertEqual(after,before)
        self.assertEqual(len(after['instances']),4)

    def test_layout_capacity_six_allocates_six_real_instances_and_preserves_snapshots(self):
        admin,product,shelf,units,body=self.layout_fixture()
        import infrastructure
        context=infrastructure.capture_context(units[3]['point_id'])
        reading=self.db.add_reading(units[3]['point_id'],self.analysis,[],captured_by='replenisher',capture_context=context)
        body['assignments'][0]['quantity']=6
        result=admin.patch('/api/admin/stores/L128',json=body)
        self.assertEqual(result.status_code,200,result.text)
        state=admin.get('/api/admin/infrastructure?store_code=L128').json()
        active=[i for i in state['instances'] if i['active']]
        self.assertEqual(len(active),6)
        self.assertEqual(state['assignments'][0]['quantity'],6)
        self.assertTrue({u['id'] for u in units}<={u['id'] for u in active})
        for label,sub in [('Desodorantes libres',product['subcategory']),('Higiene visible','Higiene')]:
            group=sorted([u for u in active if u['label']==label],key=lambda u:u['location_position'])
            self.assertEqual(len(group),3)
            self.assertEqual([u['location_position'] for u in group],[1,2,3])
            self.assertEqual([u['product_classification']['subcategories'] for u in group],[[sub]]*3)
            captured=self.span_post(group,{**product,'subcategory':sub},key='layout-capture-'+sub.replace(' ','-'))
            self.assertEqual(captured.status_code,202,captured.text)
            job=self.db.get_job(captured.json()['job_id'])
            self.assertEqual(job['payload']['linear_meters'],3.6)
            self.assertEqual(job['payload']['infrastructure']['shelf_count'],3)
        self.assertEqual(self.db.get_reading(reading['id'])['infrastructure'],context)

    def test_layout_count_is_once_per_distribution_even_with_multiple_subcategories(self):
        admin,product,shelf,units,body=self.layout_fixture()
        body['layouts'][0].update(count=4,subcategories=[product['subcategory'],'Higiene'])
        body['layouts'][1]['count']=0
        result=admin.patch('/api/admin/stores/L128',json=body)
        self.assertEqual(result.status_code,200,result.text)
        state=admin.get('/api/admin/infrastructure?store_code=L128').json()
        self.assertEqual(len([i for i in state['instances'] if i['active']]),4)
        self.assertEqual({i['label'] for i in state['instances']},{'Desodorantes libres'})

    def test_layout_stale_or_repeated_inventory_is_rejected(self):
        admin,product,shelf,units,body=self.layout_fixture()
        body['assignments'][0]['quantity']=6
        for invalid in ('stale','missing','repeated','foreign'):
            value=copy.deepcopy(body)
            if invalid=='stale':value['layout_inventory'][0]['version']-=1
            if invalid=='missing':value['layout_inventory'].pop()
            if invalid=='repeated':value['layouts'][1]['members'].append(units[0]['id'])
            if invalid=='foreign':value['layouts'][1]['members']=['outside-pdv']
            result=admin.patch('/api/admin/stores/L128',json=value)
            self.assertEqual(result.status_code,409,result.text)
        self.assertEqual(len(admin.get('/api/admin/infrastructure?store_code=L128').json()['instances']),4)

    def test_layout_type_change_keeps_members_and_reducing_quantity_keeps_assigned_identity(self):
        admin,product,shelf,units,body=self.layout_fixture()
        body['layouts'][0]['count']=0
        body['layouts'][1]['count']=1
        body['assignments'][0]['quantity']=1
        result=admin.patch('/api/admin/stores/L128',json=body)
        self.assertEqual(result.status_code,200,result.text)
        state=admin.get('/api/admin/infrastructure?store_code=L128').json()
        current=next(i for i in state['instances'] if i['active'])
        self.assertEqual(current['id'],units[3]['id'])
        self.assertEqual(current['label'],'Higiene visible')
        second=admin.post('/api/admin/shelf-types',json={'name':'G2','width_cm':150,'depths':[40,40]}).json()
        body.update(version=result.json()['version'],layout_inventory=[{'id':current['id'],'version':current['version']}],layouts=[{**body['layouts'][1],'type_id':second['id']}])
        first=next(a for a in state['assignments'] if a['type_id']==shelf['id'])
        body['assignments']=[{'type_id':shelf['id'],'quantity':0,'version':first['version']},{'type_id':second['id'],'quantity':1,'version':0}]
        result=admin.patch('/api/admin/stores/L128',json=body)
        self.assertEqual(result.status_code,200,result.text)
        current=next(i for i in admin.get('/api/admin/infrastructure?store_code=L128').json()['instances'] if i['active'])
        self.assertEqual((current['id'],current['type_id']),(units[3]['id'],second['id']))

    def test_unchanged_distributions_preserve_physical_positions_with_pending_capture(self):
        admin,product,shelf,units,body=self.layout_fixture()
        with self.db.get_conn() as conn:
            for i,unit in enumerate(units[:3]):
                conn.execute('UPDATE management_instances SET location_position=? WHERE id=?',(i*2+1,unit['id']))
        body['layouts']=[{'type_id':u['type_id'],'count':1,'members':[u['id']],'label':u['label'],'location':u['location'],
                          'category':u['product_classification']['category'],'subcategories':u['product_classification']['subcategories']} for u in units]
        pending=self.client('replenisher').post('/api/points/'+units[0]['point_id']+'/analysis-jobs',data={'by_type':'true'},files={'images':('synthetic.jpg',b'synthetic','image/jpeg')},headers={'Idempotency-Key':'unchanged-layout-pending-01'})
        self.assertEqual(pending.status_code,202,pending.text)
        result=admin.patch('/api/admin/stores/L128',json={**body,'manager':'Responsable editado'})
        self.assertEqual(result.status_code,200,result.text)
        rows=admin.get('/api/admin/infrastructure?store_code=L128').json()['instances']
        positions={u['id']:u['location_position'] for u in rows}
        self.assertEqual([positions[u['id']] for u in units[:3]],[1,3,5])

    def test_new_store_distribution_checks_total_before_creating_physical_shelves(self):
        admin,product,shelf,units,body=self.layout_fixture()
        body.pop('version');body.update(code='NEW-LAYOUT',layout_inventory=[])
        for item in body['layouts']:item['members']=[]
        body['assignments'][0]['version']=0
        invalid=admin.post('/api/admin/stores',json=body)
        self.assertEqual(invalid.status_code,409,invalid.text)
        self.assertNotIn('NEW-LAYOUT',[s['code'] for s in admin.get('/api/admin/stores').json()])
        body['assignments'][0]['quantity']=6
        saved=admin.post('/api/admin/stores',json=body)
        self.assertEqual(saved.status_code,201,saved.text)
        rows=admin.get('/api/admin/infrastructure?store_code=NEW-LAYOUT').json()['instances']
        self.assertEqual(len(rows),6)
        self.assertEqual(sorted([r['location_position'] for r in rows]),[1,1,2,2,3,3])
