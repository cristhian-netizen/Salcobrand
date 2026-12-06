"""Template instructions and catalog validation contracts; no real data writes."""
import io,re
from openpyxl import load_workbook
class TemplateGuideCases:
    def guide_book(self,path):
        response=self.client('admin').get(path);self.assertEqual(response.status_code,200,response.text[:150])
        return load_workbook(io.BytesIO(response.content))
    def named_values(self,book,name):
        sheet,reference=next(book.defined_names[name].destinations)
        return [cell.value for row in book[sheet][reference] for cell in row if cell.value is not None]
    def test_each_template_documents_every_field_and_leaves_data_sheets_empty(self):
        paths=[('/api/admin/catalog/products.xlsx?template=true',['Productos']),('/api/admin/store-transfer/workbook.xlsx?template=true',['PDV']),
               ('/api/admin/people/template.xlsx',['Personas']),('/api/admin/settings/classification/template.xlsx',['Catalogo','Asignaciones'])]
        self.create_product();self.client('admin').get('/api/admin/stores')
        for path,sheets in paths:
            book=self.guide_book(path);self.assertEqual(book['_Listas'].sheet_state,'hidden')
            instruction_rows=list(book['Instrucciones'].values)[1:]
            for name in sheets:
                sheet=book[name];self.assertEqual(sheet.max_row,1)
                self.assertEqual([row[1] for row in instruction_rows if row[0]==name],[c.value for c in sheet[1]])
                self.assertGreater(len(sheet.data_validations.dataValidation),0)
                for validation in sheet.data_validations.dataValidation:
                    self.assertFalse(validation.showDropDown);self.assertIn('5001',str(validation.sqref))
            self.assertFalse(book.vba_archive)
    def test_pdv_regions_and_communes_are_row_relative_and_use_canonical_catalog(self):
        from infrastructure import REGIONS
        book=self.guide_book('/api/admin/store-transfer/workbook.xlsx?template=true');sheet=book['PDV']
        validations={str(v.sqref):v for v in sheet.data_validations.dataValidation}
        self.assertEqual(self.named_values(book,validations['E2:E5001'].formula1),[r['name'] for r in REGIONS])
        formula=validations['F2:F5001'].formula1
        self.assertIn('$E2',formula);self.assertNotIn('$E$2',formula)
        mapping=re.search(r'VLOOKUP\(\$E2,(NV_LIST_\d+),',formula).group(1)
        region_map=self.named_values(book,mapping)
        for index in range(0,len(region_map),2):
            region=next(r for r in REGIONS if r['name']==region_map[index])
            self.assertEqual(self.named_values(book,region_map[index+1]),[c['name'] for c in region['communes']])
        self.assertEqual(len(sheet.conditional_formatting),1)
    def test_product_and_classification_dependent_choices_and_new_catalog_values(self):
        admin=self.client('admin');product=self.create_product()
        book=self.guide_book('/api/admin/catalog/products.xlsx?template=true')
        validations={str(v.sqref):v for v in book['Productos'].data_validations.dataValidation}
        self.assertEqual(self.named_values(book,validations['G2:G5001'].formula1),['Individual','Pack 2x','Pack 3x','Pack 4x','Pack 5x'])
        self.assertIn('$B2',validations['C2:C5001'].formula1)
        book=self.guide_book('/api/admin/settings/classification/template.xlsx')
        for sheet in ('Catalogo','Asignaciones'):
            validations={str(v.sqref):v for v in book[sheet].data_validations.dataValidation}
            self.assertFalse(validations['B2:B5001'].showErrorMessage)
            self.assertFalse(validations['C2:C5001'].showErrorMessage)
        self.assertTrue(next(v for v in book['Catalogo'].data_validations.dataValidation if str(v.sqref)=='D2:D5001').showErrorMessage)
    def test_extra_guide_sheets_preserve_product_import_roundtrip(self):
        admin=self.client('admin');product=self.create_product()
        book=self.guide_book('/api/admin/catalog/products.xlsx?template=true')
        from catalog_excel import COLUMNS,FIELDS,export_values
        values=export_values(product);book['Productos'].append([values.get(key,'') for key in FIELDS])
        output=io.BytesIO();book.save(output)
        response=admin.post('/api/admin/catalog/products/import',files={'file':('guided.xlsx',output.getvalue())},data={'commit':'false'})
        self.assertEqual(response.status_code,200,response.text);self.assertFalse(response.json()['errors'])
        self.assertEqual(response.json()['updates'],1)

    def test_guided_pdv_people_and_classification_imports_ignore_auxiliary_sheets(self):
        admin=self.client('admin');admin.get('/api/admin/stores')
        book=self.guide_book('/api/admin/store-transfer/workbook.xlsx?template=true')
        from store_excel import FIELDS
        values=self.store_payload('000123');book['PDV'].append([values.get(key,'') for key in FIELDS])
        output=io.BytesIO();book.save(output);response=self.transfer_excel(output.getvalue())
        self.assertEqual(response.status_code,200,response.text);self.assertFalse(response.json()['errors'])
        book=self.guide_book('/api/admin/people/template.xlsx')
        book['Personas'].append(['Persona','QA','Prueba','guide@example.cl','2026-12-05','','Vigente','guide-user','Analista','','L128'])
        output=io.BytesIO();book.save(output)
        response=admin.post('/api/admin/people/import',files={'file':('guide.xlsx',output.getvalue())},data={'commit':'false'})
        self.assertEqual(response.status_code,200,response.text);self.assertFalse(response.json()['errors'])
        book=self.guide_book('/api/admin/settings/classification/template.xlsx')
        book['Catalogo'].append(['Nueva marca de plantilla','Nueva categoría de plantilla','Nueva subcategoría de plantilla','No'])
        output=io.BytesIO();book.save(output)
        response=admin.post('/api/admin/settings/classification/import',files={'file':('guide.xlsx',output.getvalue())},data={'commit':'false'})
        self.assertEqual(response.status_code,200,response.text);self.assertFalse(response.json()['has_errors'])
