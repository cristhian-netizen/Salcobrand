"""One-reading workbook mirrors the visible detail, without recomputing model results."""
import io
import json
from openpyxl import load_workbook
from openpyxl.styles import Alignment,Font,PatternFill
from openpyxl.utils import get_column_letter

STATUS={'ok':'En planograma','low':'Bajo lo esperado','missing':'Falta','foreign':'Fuera de planograma','match':'Identificado','confirmed':'Confirmado','unmatched':'Sin identificar','unreadable':'Ilegible','gap':'Espacio vacío','quiebre':'Quiebre','baja':'A la baja','bajo':'Bajo esperado','sube':'Sube','estable':'Estable','none':'Sin datos'}
NAMES={'stock':'Stock observado','space':'Espacio ocupado','price':'Rótulos de precio','organization':'Orden por categoría'}
def state(value):return STATUS.get(value,value or '—')
def yes(value):return 'Sí' if value else 'No'
def build(reading,row):
    from measurement_reports import xlsx_bytes
    book=load_workbook(io.BytesIO(xlsx_bytes([row])));book.active.title='Medición'
    context=reading.get('infrastructure') or {};comparison=reading.get('compliance') or {};standards=reading.get('standards') or {}
    def table(name,headers,rows):
        sheet=book.create_sheet(name);sheet.append(headers)
        for values in rows:sheet.append(values)
        return sheet
    table('Indicadores',['Concepto','Valor'],[
        ['Puntaje de exhibición',standards.get('overall_score')],['Clasificación',standards.get('grade')],
        ['Cumplimiento de planograma (%)',comparison.get('compliance_pct')],['Caras detectadas',reading.get('total_facings')],
        ['Detecciones inciertas',reading.get('needs_review')],['Niveles detectados',reading.get('shelf_levels_detected')],['Espacio vacío (%)',reading.get('empty_space_pct')]])
    table('Desglose del puntaje',['Componente','Puntaje','Peso base (%)','Peso efectivo (%)','Aporte al puntaje','Datos del cálculo'],[
        [NAMES.get(item['key'],item['key']),item.get('score'),item.get('base_weight_pct'),item.get('effective_weight_pct'),item.get('contribution'),json.dumps(item.get('inputs',{}),ensure_ascii=False)]
        for item in (standards.get('breakdown') or {}).get('components',[])])
    table('Hallazgos',['Hallazgo'],[[text] for text in standards.get('findings',[])])
    table('Captura',['Campo','Valor'],[
        ['Nombre de góndola',context.get('label','')],['Descripción manual',context.get('manual_description','')],
        ['Tipo de góndola',(context.get('registered_shelf') or {}).get('type_name') or context.get('type_name','')],
        ['Ubicación / conjunto',(context.get('registered_shelf') or {}).get('location') or context.get('location','')],
        ['Góndolas consecutivas',context.get('shelf_count',1)],['Categoría de captura',context.get('category','')],
        ['Subcategorías de captura',', '.join(context.get('subcategories',[])) or context.get('subcategory','')],
        ['Ancho metro-góndola (m)',reading.get('linear_meters')],['Niveles configurados',len(context.get('depths',[])) or None],
        ['Profundidades por nivel (cm)','; '.join(f'Nivel {i+1}: {d}' for i,d in enumerate(context.get('depths',[])))],
        ['Planograma',comparison.get('planogram_name') or (reading.get('planogram_reference') or {}).get('name') or 'Sin planograma'],
        ['Coincidencia (%)',comparison.get('compliance_pct')],['Margen de profundidad (%)',(reading.get('capacity') or {}).get('dimensionMarginPct')]])
    table('Productos detectados',['Producto','Marca','Categoría detectada','Nivel','Posición','Caras','Estado','Confianza (%)','Texto leído','Confianza limitada','Banda planograma','Posición planograma','Otra repisa'],[
        ['producto no identificado' if p.get('match_status')=='unmatched' else p.get('product'),p.get('brand'),p.get('category'),p.get('shelf_level'),p.get('position_index'),p.get('facings'),state(p.get('planogram_status') or p.get('match_status')),
         round(p['confidence']*100) if isinstance(p.get('confidence'),(int,float)) else None,p.get('product') if p.get('match_status')=='unmatched' else '',yes(p.get('needs_review')),p.get('planogram_band'),p.get('planogram_position'),yes(p.get('planogram_other_level'))]
        for p in reading.get('products',[])])
    if comparison:
        table('Comparación planograma',['Producto esperado','Nivel','Posición','Caras esperadas','Caras detectadas','Estado','Sección','Etiqueta','Encontrado en nivel','Encontrado en posición','Precio (CLP)','Otra repisa','Fuera de orden'],[
            [p.get('title'),p.get('band'),p.get('position_in_section'),p.get('expected_facings'),p.get('detected_facings'),state(p.get('status')),p.get('section_label'),p.get('tag'),p.get('found_level'),p.get('found_position'),p.get('price_clp'),yes(p.get('otro_nivel')),yes(p.get('orden_incorrecto'))] for p in comparison.get('items',[])])
        table('Fuera de planograma',['Producto'],[[p.get('product')] for p in comparison.get('foreign_products',[])])
    table('Reposición',['Producto','Posición','Faltan','Valor (CLP)','Estado'],[
        [p.get('title'),str(p.get('section_label') or '')+' · '+str(p.get('position_in_section') or ''),p.get('deficit'),p.get('deficit_value_clp'),state(p.get('status'))] for p in comparison.get('replenishment',[])])
    table('Capacidad por dimensiones',['Producto','Nivel / posición','Profundidad cm','Espesor cm','Máximo por cara','Máximo total','Correspondencia'],[
        [p.get('product'),str(p.get('level') or '')+' / '+str(p.get('position') or ''),p.get('depthCm'),p.get('thicknessCm'),p.get('unitsPerFacing'),p.get('maximumUnits'),p.get('matchReason')] for p in (reading.get('capacity') or {}).get('products',[])])
    for sheet in book:
        for cells in sheet:
            for cell in cells:
                cell.alignment=Alignment(wrap_text=True,vertical='top')
                if isinstance(cell.value,str):cell.data_type='s'
        if sheet.title=='Medición':continue
        for cell in sheet[1]:cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='143445')
        for index in range(1,sheet.max_column+1):sheet.column_dimensions[get_column_letter(index)].width=48 if index==1 or sheet.title in ('Captura','Hallazgos') else 24
        sheet.freeze_panes='A2';sheet.auto_filter.ref=sheet.dimensions
    output=io.BytesIO();book.save(output);return output.getvalue()
