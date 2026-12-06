"""Export filters, complete preview contracts and detail parity with modal data."""
import csv,io,json
from openpyxl import load_workbook
class DownloadParityCases:
    def test_products_export_respects_filters_and_preview_matches_all_template_fields(self):
        product=self.create_product(sku='KEEP',name='Producto coincidente')
        self.create_product(sku='OTHER',name='Producto distinto')
        admin=self.client('admin')
        data=admin.get('/api/admin/catalog/products.xlsx?search=KEEP').content
        book=load_workbook(io.BytesIO(data));rows=list(book['Productos'].values)
        self.assertEqual(len(rows),2);self.assertEqual(rows[1][5],'KEEP')
        preview=admin.post('/api/admin/catalog/products/import',files={'file':('products.xlsx',data)},data={'commit':'false'}).json()
        self.assertFalse(preview['errors'])
        self.assertEqual([column[1] for column in preview['columns'][:-1]],list(rows[0]))
        record=preview['sample'][0]
        for column,value in zip(preview['columns'][:-1],rows[1]):
            if isinstance(value,(int,float)):self.assertAlmostEqual(record[column[0]],value,places=7)
            else:self.assertEqual(record[column[0]],value if value is not None else '')
        self.assertNotIn('photo',record)
        empty=admin.get('/api/admin/catalog/products.xlsx?category=UNKNOWN').content
        self.assertEqual(load_workbook(io.BytesIO(empty)).active.max_row,1)

    def test_pdv_export_preserves_named_consecutive_distributions_and_preview_headers(self):
        admin,product,shelf,units,_,_=self.span_fixture()
        response=admin.get('/api/admin/store-transfer/workbook.xlsx?search=L128')
        book=load_workbook(io.BytesIO(response.content));sheet=book['Distribuciones'];rows=list(sheet.values)
        self.assertEqual(len(rows),5) # four differently named distributions, no unrelated store
        self.assertEqual({r[0] for r in rows[1:]},{'L128'})
        self.assertEqual({r[5] for r in rows[1:]},{product['category']})
        self.assertEqual({r[6] for r in rows[1:]},{product['subcategory']})
        self.assertEqual(rows[1][10],'Nivel 1: 35.0; Nivel 2: 40.0')
        preview=self.transfer_excel(response.content).json()
        self.assertFalse(preview['errors']);self.assertEqual([c[1] for c in preview['columns'][:-1]],[c.value for c in book['PDV'][1]])

    def test_dashboard_downloads_match_summary_tables(self):
        self.dashboard_fixture();client=self.client('viewer')
        data=client.get('/api/dashboard?to=2026-11-12').json()
        def download(kind):return list(csv.reader(io.StringIO(client.get('/api/dashboard/export/'+kind+'.csv?to=2026-11-12').content.decode('utf-8-sig')),delimiter=';'))
        locations=download('locations');self.assertEqual(locations[0],['Región','Comuna','PDV','Encargado de Local','Mediciones','Rechazos','Tasa de rechazo (%)'])
        self.assertEqual(len(locations)-1,len([r for r in data['locations'] if r['count']]))
        authors=download('rejections');self.assertEqual(authors[0],['Persona','Mediciones realizadas','Rechazos','Tasa de rechazo (%)'])
        self.assertEqual(len(authors)-1,len(data['authors']))
        for row,expected in zip(authors[1:],data['authors']):self.assertEqual(row[:3],[expected['name'],str(expected['count']),str(expected['rejected'])])

    def test_individual_export_contains_modal_metrics_and_detail_tables(self):
        from reading_workbook import build
        reading=self.db.get_reading(self.own['id']);row=self.client('admin').get('/api/reports/measurements').json()['rows'][0]
        reading['products']=[{'product':'=OCR','match_status':'unmatched','confidence':0.1234,'needs_review':True,'shelf_level':1,'position_index':2,'facings':1}]
        reading['capacity']={'dimensionMarginPct':10,'products':[{'product':'Prueba','level':1,'position':2,'depthCm':40,'thicknessCm':5,'unitsPerFacing':8,'maximumUnits':16}]}
        reading['compliance']={'planogram_name':'Plan QA','compliance_pct':75,'items':[{'title':'Esperado','band':1,'position_in_section':2,'found_level':2,'found_position':3,'price_clp':1234,'otro_nivel':True}],
            'replenishment':[{'title':'Esperado','section_label':'Centro','position_in_section':2,'deficit':3,'deficit_value_clp':5000,'status':'low'}]}
        book=load_workbook(io.BytesIO(build(reading,row)))
        for name in ('Indicadores','Desglose del puntaje','Hallazgos','Captura','Reposición','Capacidad por dimensiones','Comparación planograma'):self.assertIn(name,book.sheetnames)
        products=book['Productos detectados'];self.assertEqual(products['A2'].value,'producto no identificado');self.assertEqual(products['I2'].value,'=OCR');self.assertEqual(products['I2'].data_type,'s');self.assertEqual(products['J2'].value,'Sí')
        self.assertEqual(book['Comparación planograma']['I2'].value,2);self.assertEqual(book['Reposición']['C2'].value,3)
        self.assertEqual(book['Capacidad por dimensiones']['F2'].value,16)
        self.assertEqual(book['Desglose del puntaje'].max_row,5)

    def test_people_and_classification_previews_include_their_template_fields(self):
        from people_excel import COLUMNS
        admin=self.client('admin');admin.get('/api/admin/stores')
        values={'names':'Persona','paternal':'QA','maternal':'Prueba','username':'preview-user','email':'preview@example.test','role':'analyst','status':'Vigente','position':'Analista','storeCode':'L128','startDate':'2026-01-02','endDate':''}
        content=self.people_excel_file([values])
        response=admin.post('/api/admin/people/import',files={'file':('people.xlsx',content)},data={'commit':'false'})
        self.assertEqual(response.status_code,200,response.text);preview=response.json();self.assertFalse(preview['errors'])
        self.assertEqual([c[1] for c in preview['columns'][:-1]],COLUMNS)
        self.assertEqual(preview['sample'][0]['storeCode'],'L128');self.assertEqual(preview['sample'][0]['role'],'analyst')
        product=self.create_product();rows=[{'sheet':'Catalogo','row':2,'values':{'Submarca':product['subBrand'],'Categoría':product['category'],'Subcategoría':product['subcategory'],'Marca propia':'Sí'}},
            {'sheet':'Asignaciones','row':2,'values':{'SKU':product['sku'],'Categoría':product['category'],'Subcategoría':product['subcategory'],'Submarca':product['subBrand']}}]
        import classification_transfer
        result=classification_transfer.transfer(rows,'admin')
        self.assertEqual(result['rows'][0]['subBrand'],product['subBrand']);self.assertEqual(result['rows'][0]['ownBrand'],'Sí')
        self.assertEqual(result['rows'][1]['sku'],product['sku']);self.assertEqual(result['rows'][1]['subBrand'],product['subBrand'])
