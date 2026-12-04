"""Capture regressions: duplicate submissions, scope, recovery and actual image decoding."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import io
import json
import os
from pathlib import Path
from unittest.mock import patch

import httpx
from PIL import Image
from starlette.datastructures import UploadFile


class CaptureCases:
    def test_subcategory_planogram_preview_is_scoped_and_reads_pdf_without_edit_access(self):
        import base64
        from pypdf import PdfWriter
        product=self.create_product();classification=self.multi_classification();admin=self.client('admin')
        admin.get('/api/admin/stores')
        pdf=io.BytesIO();writer=PdfWriter();writer.add_blank_page(width=300,height=400);writer.add_blank_page(width=300,height=400);writer.write(pdf)
        body={**self.plan_fields(product),**classification,'photo':'','document':'data:application/pdf;base64,'+base64.b64encode(pdf.getvalue()).decode(),'document_name':'referencia.pdf'}
        plan=self.legacy_multi_plan(product,classification,**{k:body[k] for k in ('photo','document','document_name')})
        client=self.client('replenisher');path='/api/capture/planograms'
        query=[('store','L128'),('category',classification['category']),('subcategories','Desodorantes'),('subcategories','Higiene')]
        response=client.get(path,params=query);self.assertEqual(response.status_code,200,response.text)
        self.assertEqual([p['id'] for p in response.json()],[plan['id']])
        self.assertNotIn('document',response.json()[0]);self.assertEqual(response.headers['cache-control'],'no-store')
        detail=client.get(path+'/'+plan['id'],params={'store':'L128'})
        self.assertEqual(detail.status_code,200,detail.text);self.assertEqual(detail.json()['document_pages'],2)
        self.assertTrue(detail.json()['document'].startswith('data:application/pdf;base64,'))
        self.assertEqual(self.client('analyst').get(path,params=query).status_code,200)
        self.assertEqual(self.client('viewer').get(path,params=query).status_code,403)
        self.assertEqual(self.client(None).get(path,params=query).status_code,401)
        self.assertEqual(client.get(path+'/'+plan['id'],params={'store':'L130'}).status_code,403)
        self.assertEqual(client.get(path+'/'+plan['id'],params={'store':'L129'}).status_code,404)
        self.assertEqual(client.get(path,params={'store':'L128','category':classification['category']}).json(),[])
        retired=admin.patch('/api/admin/catalog/planograms/'+plan['id'],json={**{k:v for k,v in body.items() if k not in ('category','subcategories')},'status':'Inactivo','version':1});self.assertEqual(retired.status_code,200,retired.text)
        self.assertEqual(client.get(path,params=query).json(),[])
        self.assertEqual(client.get(path+'/'+plan['id'],params={'store':'L128'}).status_code,404)

    def test_manual_type_override_keeps_planogram_reference_and_dimensions(self):
        product=self.create_product();plan=self.save_plan(product);shelf=self.create_type();admin=self.client('admin')
        admin.put('/api/admin/stores/L128/shelf-assignments/'+shelf['id'],json={'quantity':1,'version':0}).raise_for_status()
        point=next(p for p in self.client('replenisher').get('/api/summary').json()['points'] if p.get('infrastructure'))
        self.db.set_point_planogram(point['id'],plan['id'])
        fields={'manual_override':'true','reference_point_id':point['id'],'levels':'2','depths':['25','35'],'linear_meters':'1.5'}
        client=self.client('replenisher')
        response=client.post('/api/stores/L128/analysis-jobs',headers={'Idempotency-Key':'keep-plan-manual-reference-001'},data=fields,files={'images':('photo.jpg',b'synthetic','image/jpeg')})
        self.assertEqual(response.status_code,202,response.text)
        payload=self.db.get_job(response.json()['job_id'])['payload']
        self.assertEqual(payload['plan_snapshot']['id'],plan['id'])
        self.assertEqual(payload['infrastructure']['depths'],[25,35])
        self.assertEqual(payload['linear_meters'],1.5)
        self.assertEqual(payload['infrastructure']['captureMode'],'manual')
        self.assertEqual(admin.get('/api/admin/shelf-types').json()[0]['width_cm'],shelf['width_cm'])
        bad=client.post('/api/stores/L129/analysis-jobs',headers={'Idempotency-Key':'wrong-store-reference-001'},data=fields,files={'images':('photo.jpg',b'synthetic','image/jpeg')})
        self.assertEqual(bad.status_code,403)

    def test_replenisher_geography_is_assigned_and_administratively_ordered(self):
        admin=self.client('admin');admin.get('/api/admin/stores')
        with self.db.get_conn() as conn:
            conn.execute("UPDATE management_stores SET region='Metropolitana de Santiago',commune='Santiago' WHERE code='L128'")
            conn.execute("UPDATE management_stores SET region='Arica y Parinacota',commune='Arica' WHERE code='L129'")
            conn.execute("UPDATE management_stores SET region='Valparaíso',commune='Viña del Mar' WHERE code='L130'")
        regions=self.client('replenisher').get('/api/location-catalog').json()['regions']
        self.assertEqual([r['code'] for r in regions],['15','13'])
        self.assertEqual([[c['name'] for c in r['communes']] for r in regions],[['Arica'],['Santiago']])
        all_regions=admin.get('/api/admin/location-catalog').json()['regions']
        self.assertEqual([r['code'] for r in all_regions],['15','01','02','03','04','05','13','06','07','16','08','09','14','10','11','12'])
        with self.db.get_conn() as conn:
            conn.execute("UPDATE users SET store_ids_json='[]',store_id=NULL WHERE username='replenisher'")
        self.assertEqual(self.client('replenisher').get('/api/location-catalog').json()['regions'],[])

    def test_manual_override_geometry_and_preloaded_type_are_frozen_without_changing_masters(self):
        admin=self.client('admin');admin.get('/api/admin/stores');shelf=self.create_type()
        admin.put('/api/admin/stores/L128/shelf-assignments/'+shelf['id'],json={'quantity':1,'version':0}).raise_for_status()
        before=admin.get('/api/admin/shelf-types').json()
        client=self.client('replenisher')
        types=client.get('/api/capture/options').json()['types']
        self.assertEqual([(t['store_code'],t['id']) for t in types],[('L128',shelf['id'])])
        point=next(p for p in client.get('/api/summary').json()['points'] if p.get('infrastructure',{} ) and p['infrastructure']['type_id']==shelf['id'])
        response=client.post('/api/points/'+point['id']+'/analysis-jobs',headers={'Idempotency-Key':'preloaded-type-capture-001'},data={'by_type':'true','linear_meters':'5'},files={'images':('photo.jpg',b'synthetic','image/jpeg')})
        self.assertEqual(response.status_code,202,response.text)
        payload=self.db.get_job(response.json()['job_id'])['payload']
        self.assertEqual(payload['linear_meters'],shelf['width_cm']/100)
        self.assertEqual(payload['infrastructure']['captureMode'],'type')
        fields={'manual_override':'true','levels':'2','depths':['30','45']}
        def send(data=fields,key='override-geometry-request-001',store='L128'):
            return client.post('/api/stores/'+store+'/analysis-jobs',headers={'Idempotency-Key':key},data=data,files={'images':('photo.jpg',b'synthetic','image/jpeg')})
        result=send();self.assertEqual(result.status_code,202,result.text)
        snapshot=self.db.get_job(result.json()['job_id'])['payload']
        self.assertIsNone(snapshot['linear_meters'])
        self.assertEqual(snapshot['infrastructure']['depths'],[30,45])
        self.assertEqual(snapshot['infrastructure']['levels'],2)
        self.assertEqual(send().json()['job_id'],result.json()['job_id'])
        self.assertEqual(send({**fields,'depths':['30','40']}).status_code,409)
        self.assertEqual(send({**fields,'depths':['30']},key='invalid-depth-count-001').status_code,400)
        self.assertEqual(send({**fields,'depths':['30','nan']},key='invalid-depth-value-001').status_code,400)
        self.assertEqual(send(store='L130').status_code,403)
        self.assertEqual(admin.get('/api/admin/shelf-types').json(),before)

    def test_capture_uses_all_planogram_subcategories_and_freezes_reference(self):
        product=self.create_product();classification=self.multi_classification()
        admin=self.client('admin');admin.get('/api/admin/stores')
        plan=self.legacy_multi_plan(product,classification)
        self.db.set_point_planogram('point-a',plan['id'])
        self.client('replenisher').get('/api/capture/options').raise_for_status()
        point=next(p for p in self.client('analyst').get('/api/summary').json()['points'] if p['id']=='point-a')
        self.assertNotIn('planogram_classification',point)  # Shared reference is selected by PDV/classification, not physical pointer.
        client=self.client('replenisher')
        response=client.post('/api/points/point-a/analysis-jobs',headers={'Idempotency-Key':'multi-subcategory-plan-001'},
                             data={'category':'Cuidado personal','subcategories':['Desodorantes']},files={'images':('photo.jpg',b'synthetic','image/jpeg')})
        self.assertEqual(response.status_code,202,response.text)
        payload=self.db.get_job(response.json()['job_id'])['payload']
        self.assertEqual(payload['infrastructure']['subcategories'],classification['subcategories'])
        self.assertEqual(payload['plan_snapshot']['subcategories'],classification['subcategories'])
        manual=client.post('/api/stores/L129/analysis-jobs',headers={'Idempotency-Key':'multi-manual-capture-001'},
                           data={**classification,'linear_meters':'1.2'},files={'images':('photo.jpg',b'synthetic','image/jpeg')})
        self.assertEqual(manual.status_code,202,manual.text)
        self.assertEqual(self.db.get_job(manual.json()['job_id'])['payload']['infrastructure']['subcategories'],classification['subcategories'])

    def test_manual_capture_is_scoped_idempotent_and_preserves_shelf_masters(self):
        self.client('admin').get('/api/admin/stores')
        product = self.create_product()
        client = self.client('replenisher')
        options = client.get('/api/capture/options').json()
        self.assertEqual(set(options['manual_stores']), {'L128', 'L129'})
        self.assertIn(product['subcategory'], options['categories'][product['category']])
        fields = {'linear_meters': '1.2', 'category': product['category'], 'subcategory': product['subcategory']}
        def send(store='L128', key='manual-capture-request-001', data=None):
            return client.post('/api/stores/'+store+'/analysis-jobs', headers={'Idempotency-Key':key},
                               data=fields if data is None else data, files={'images':('photo.jpg', b'synthetic','image/jpeg')})
        first = send()
        self.assertEqual(first.status_code, 202, first.text)
        job = self.db.get_job(first.json()['job_id'])
        self.assertEqual(job['payload']['infrastructure'], {'category': product['category'], 'subcategory': product['subcategory'],
                                                          'captureMode': 'manual', 'manualWidthCm': 120, 'capturedProfile':'replenisher'})
        self.assertEqual(job['payload']['linear_meters'], 1.2)
        self.assertIsNone(job['payload']['planogram_id'])
        self.assertEqual(send().json()['job_id'], job['job_id'])
        self.assertEqual(self.jobs._dispatch.call_count, 1)
        self.assertEqual(send('L130').status_code, 403)
        self.assertEqual(send(key='bad-width-request-001', data={**fields, 'linear_meters':0}).status_code, 400)
        self.assertEqual(send(key='bad-class-request-001', data={**fields, 'subcategory':'Incorrecta'}).status_code, 400)
        self.assertEqual(self.capture(client, point=job['point_id']).status_code, 400)
        with self.db.get_conn() as conn:
            for table in ('management_shelf_types', 'management_instances', 'management_assignments'):
                self.assertEqual(conn.execute('SELECT COUNT(*) FROM '+table).fetchone()[0], 0)
        shelf = self.create_type()
        response = self.client('admin').put('/api/admin/stores/L129/shelf-assignments/'+shelf['id'], json={'quantity':1,'version':0})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(send('L129', 'assigned-manual-request-001').status_code, 409)
        self.assertNotIn('L129', client.get('/api/capture/options').json()['manual_stores'])

    def test_capture_category_snapshot_and_changed_idempotency_payload(self):
        product = self.create_product()
        client = self.client('analyst')
        data = {'category': product['category'], 'subcategory': product['subcategory']}
        def send(values):
            return client.post('/api/points/point-a/analysis-jobs',headers={'Idempotency-Key':'classified-capture-001'},
                               data=values,files={'images':('photo.jpg',b'synthetic','image/jpeg')})
        first = send(data)
        self.assertEqual(first.status_code, 202, first.text)
        job = self.db.get_job(first.json()['job_id'])
        self.assertEqual(job['payload']['infrastructure']['subcategory'], product['subcategory'])
        self.assertEqual(send(data).json()['job_id'], job['job_id'])
        self.assertEqual(send({**data, 'subcategory':'Otra'}).status_code, 409)

    def test_capture_location_catalog_keeps_all_communes_and_store_scope(self):
        self.assertEqual(self.client(None).get('/api/location-catalog').status_code, 401)
        for username in ('admin', 'analyst', 'replenisher', 'viewer', 'legacy-tienda'):
            response = self.client(username).get('/api/location-catalog')
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(set(response.json()), {'regions'})
            regions = response.json()['regions']
            if username in ('replenisher','legacy-tienda'):
                self.assertEqual(regions, [])
                continue
            self.assertEqual(len(regions), 16)
            self.assertEqual(sum(len(region['communes']) for region in regions), 346)
            metropolitan = next(region for region in regions if region['code'] == '13')
            self.assertEqual(len(metropolitan['communes']), 52)
        self.assertEqual({store['code'] for store in self.client('replenisher').get('/api/stores').json()}, {'L128', 'L129'})
        self.assertEqual({store['code'] for store in self.client('legacy-tienda').get('/api/stores').json()}, {'L128'})
        self.db.create_user('unassigned-scan', *self.auth.hash_password('test-password'), role='replenisher', store_ids=[])
        self.assertEqual(self.client('unassigned-scan').get('/api/stores').json(), [])
        self.assertEqual(self.client('replenisher').get('/api/points/point-c').status_code, 403)

    def capture(self, client, key="capture-request-001", point="point-a"):
        return client.post('/api/points/'+point+'/analysis-jobs', headers={'Idempotency-Key':key},
                           files={'images':('photo.jpg',b'synthetic','image/jpeg')})

    def test_capture_permissions_and_job_ownership(self):
        for role in (None,'admin','viewer'):
            self.assertEqual(self.capture(self.client(role)).status_code,401 if role is None else 403)
        first=self.capture(self.client('analyst')).json()
        second=self.capture(self.client('replenisher')).json()
        self.assertNotEqual(first['job_id'],second['job_id'])
        self.assertEqual(self.client('replenisher').get('/api/analysis-jobs/'+first['job_id']).status_code,404)
        self.assertEqual(self.client('viewer').get('/api/analysis-jobs/'+first['job_id']).status_code,404)
        self.assertEqual(self.client('admin').get('/api/analysis-jobs/'+first['job_id']).status_code,200)
        self.assertEqual(self.capture(self.client('replenisher'),point='point-c').status_code,403)
        self.assertEqual([j['job_id'] for j in self.client('replenisher').get('/api/analysis-jobs').json()],[second['job_id']])

    def test_capture_retries_keep_one_job_and_reject_changed_photos(self):
        client=self.client('analyst')
        first=self.capture(client);second=self.capture(client)
        self.assertEqual(first.status_code,202,first.text)
        self.assertEqual(first.json()['job_id'],second.json()['job_id'])
        self.assertEqual(self.jobs._dispatch.call_count,1)
        self.core.read_image_uploads.return_value=[(b'different','image/jpeg')]
        self.assertEqual(self.capture(client).status_code,409)
        self.assertEqual(self.jobs._dispatch.call_count,1)
        found=client.get('/api/analysis-requests/capture-request-001').json()
        self.assertEqual(found['job_id'],first.json()['job_id'])

    def test_concurrent_capture_retries_dispatch_once(self):
        clients=[self.client('analyst'),self.client('analyst')]
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses=list(pool.map(self.capture,clients))
        self.assertTrue(all(r.status_code==202 for r in responses),[r.text for r in responses])
        self.assertEqual(responses[0].json()['job_id'],responses[1].json()['job_id'])
        self.assertEqual(self.jobs._dispatch.call_count,1)
        with self.db.get_conn() as conn:
            self.assertEqual(conn.execute('SELECT COUNT(*) AS n FROM management_capture_requests').fetchone()['n'],1)

    def test_completed_capture_and_remote_recovery(self):
        client=self.client('replenisher');job=self.capture(client).json()
        self.db.finish_job(job['job_id'],'done',reading_id=self.own['id'])
        done=client.get('/api/analysis-jobs/'+job['job_id']).json()
        self.assertEqual(done['reading']['id'],self.own['id'])
        self.assertNotIn('payload',done)
        other=self.capture(client,key='capture-request-recovery').json()
        with self.db.get_conn() as conn:
            row=conn.execute('SELECT payload_json FROM api_jobs WHERE job_id=?',(other['job_id'],)).fetchone()
            payload=json.loads(row['payload_json']);payload['remote_submitted']=True
            conn.execute('UPDATE api_jobs SET payload_json=? WHERE job_id=?',(json.dumps(payload),other['job_id']))
        self.db.finish_job(other['job_id'],'failed',error='engine_error: ValueError: Respuesta interrumpida')
        failed=client.get('/api/analysis-jobs/'+other['job_id']).json()
        self.assertTrue(failed['can_recover'])
        resumed=client.post('/api/analysis-jobs/'+other['job_id']+'/resume')
        self.assertEqual(resumed.status_code,202,resumed.text)
        self.assertEqual(resumed.json()['status'],'queued')
        self.assertEqual(client.post('/api/analysis-jobs/'+other['job_id']+'/resume').status_code,409)

    def test_expired_capture_key_does_not_create_another_analysis(self):
        client=self.client('analyst');job=self.capture(client).json()
        with self.db.get_conn() as conn:
            conn.execute('DELETE FROM api_jobs WHERE job_id=?',(job['job_id'],))
        self.assertEqual(self.capture(client).status_code,410)
        self.assertEqual(self.jobs._dispatch.call_count,1)

    def test_remote_capture_waits_for_pending_or_ambiguous_result(self):
        client=self.client('analyst')
        with patch.object(self.core,'remote_enabled',return_value=True,create=True):
            job=self.capture(client).json()
            self.assertEqual(self.capture(client,key='another-capture-request').status_code,409)
            with self.db.get_conn() as conn:
                row=conn.execute('SELECT payload_json FROM api_jobs WHERE job_id=?',(job['job_id'],)).fetchone()
                payload=json.loads(row['payload_json']);payload['remote_submitted']=True
                conn.execute('UPDATE api_jobs SET payload_json=? WHERE job_id=?',(json.dumps(payload),job['job_id']))
            self.db.finish_job(job['job_id'],'failed',error='Interrupted response')
            self.assertEqual(self.capture(client,key='another-capture-request').status_code,409)
            self.db.finish_job(job['job_id'],'done',reading_id=self.own['id'])
            self.assertEqual(self.capture(client,key='another-capture-request').status_code,202)

    def test_real_image_validation_orientation_and_limits(self):
        location=Path(__file__).resolve().parents[1]/'core.py'
        spec=importlib.util.spec_from_file_location('_capture_real_core',location)
        real=importlib.util.module_from_spec(spec);spec.loader.exec_module(real)
        buffer=io.BytesIO();photo=Image.new('RGB',(20,40),'white');exif=photo.getexif();exif[274]=6
        photo.save(buffer,'JPEG',exif=exif)
        upload=UploadFile(io.BytesIO(buffer.getvalue()),filename='rotated.jpg',headers={'content-type':'image/jpeg'})
        # Starlette accepts a Headers instance for content_type.
        from starlette.datastructures import Headers
        upload.headers=Headers({'content-type':'image/jpeg'})
        images=asyncio.run(real.read_image_uploads([upload],max_bytes_each=100000,max_bytes_total=100000))
        with Image.open(io.BytesIO(images[0][0])) as normalized:
            self.assertEqual(normalized.size,(40,20))
        invalid=UploadFile(io.BytesIO(b'<svg>bad</svg>'),filename='bad.jpg',headers=Headers({'content-type':'image/jpeg'}))
        with self.assertRaises(ValueError):
            asyncio.run(real.read_image_uploads([invalid]))
        with self.assertRaises(ValueError):
            asyncio.run(real.read_image_uploads([upload]*7))

    def test_remote_adapter_recovers_interrupted_response_without_resubmitting(self):
        import remote_model
        calls=[];posted=False;temporary_failure=False
        remote_reading={'id':101,'point_id':'REMOTE-QA','products':[{'product':'Real contract sample','facings':2}],
                        'total_facings':2,'shelf_levels_detected':1,'empty_space_pct':3,'categories':[],'notes':'','engine':{'images':[]}}
        def handler(request):
            nonlocal posted,temporary_failure
            calls.append((request.method,request.url.path))
            if request.url.path=='/api/auth/login':
                return httpx.Response(200,json={'username':'service'})
            if request.method=='POST' and request.url.path.endswith('/analyze'):
                posted=True
                raise httpx.ReadTimeout('interrupted',request=request)
            if posted and not temporary_failure:
                temporary_failure=True
                return httpx.Response(503,json={'detail':'Temporary interruption'})
            return httpx.Response(200,json={'id':'REMOTE-QA','readings':[remote_reading] if posted else []})
        transport=httpx.MockTransport(handler)
        client=httpx.Client(base_url='https://model.example',transport=transport)
        self.db.create_job('remote-adapter','app','point-a',{'user':'analyst'})
        env={'NEURAVISION_REMOTE_URL':'https://model.example','NEURAVISION_REMOTE_USERNAME':'service',
             'NEURAVISION_REMOTE_PASSWORD':'private-test-password','NEURAVISION_REMOTE_POINT_MAP':'{"point-a":"REMOTE-QA"}'}
        with patch.dict(os.environ,env),patch.object(remote_model.httpx,'Client',return_value=client):
            analysis=remote_model.analyze('point-a',[(b'photo','image/jpeg')],job_id='remote-adapter')
        self.assertEqual(sum(method=='POST' and path.endswith('/analyze') for method,path in calls),1)
        self.assertEqual(analysis['engine']['remote']['reading_id'],101)
        self.assertNotIn('private-test-password',json.dumps(analysis))
        self.assertTrue(self.db.get_job('remote-adapter')['payload']['remote_submitted'])

    def test_remote_plan_reference_is_versioned_before_upload(self):
        import remote_model
        product=self.create_product();plan=self.save_plan(product)
        snapshot=self.db.get_planogram(plan['id'])
        calls=[]
        def handler(request):
            calls.append((request.method,request.url.path))
            if request.url.path=='/api/auth/login':
                return httpx.Response(200,json={'username':'service'})
            if request.method=='GET' and request.url.path.startswith('/api/planograms/'):
                return httpx.Response(404)
            if request.url.path=='/api/admin/planograms':
                submitted=json.loads(request.content)
                self.assertTrue(submitted['id'].startswith('MIGLOCAL-PG-'))
                self.assertEqual(submitted['items'][0]['title'],product['name'])
                self.assertNotIn('photo',submitted)
                return httpx.Response(201,json={'id':submitted['id']})
            if request.method=='PUT':
                return httpx.Response(200,json={'ok':True})
            if request.method=='POST' and request.url.path.endswith('/analyze'):
                return httpx.Response(200,json={'id':1,'point_id':'REMOTE-QA','products':[],'engine':{}})
            return httpx.Response(200,json={'id':'REMOTE-QA','planogram_id':None,'readings':[]})
        client=httpx.Client(base_url='https://model.example',transport=httpx.MockTransport(handler))
        env={'NEURAVISION_REMOTE_URL':'https://model.example','NEURAVISION_REMOTE_USERNAME':'service',
             'NEURAVISION_REMOTE_PASSWORD':'private-test-password','NEURAVISION_REMOTE_POINT_MAP':'{"point-a":"REMOTE-QA"}'}
        with patch.dict(os.environ,env),patch.object(remote_model.httpx,'Client',return_value=client):
            remote_model.analyze('point-a',[(b'photo','image/jpeg')],plan_snapshot=snapshot)
        assigned=next(index for index,(method,_) in enumerate(calls) if method=='PUT')
        uploaded=next(index for index,(method,path) in enumerate(calls) if method=='POST' and path.endswith('/analyze'))
        self.assertLess(assigned,uploaded)
