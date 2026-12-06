"""Native Excel template guidance and row-relative catalog validations; no macros."""
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.utils import get_column_letter

LIMIT=5001
class Guide:
    def __init__(self,book):
        self.book=book;self.lists=book.create_sheet('_Listas');self.column=0;self.index=0
        self.empty=self.values([], 'Lista vacía')
    def name(self,reference):
        self.index+=1;name=f'NV_LIST_{self.index}'
        self.book.defined_names.add(DefinedName(name,attr_text=reference));return name
    def text(self,row,column,value):
        cell=self.lists.cell(row,column,value);cell.data_type='s'
    def values(self,values,label):
        values=list(dict.fromkeys(str(v) for v in values if v is not None and str(v)!=''))
        self.column+=1;column=self.column;letter=get_column_letter(column)
        self.text(1,column,label)
        for row,value in enumerate(values,2):self.text(row,column,value)
        return self.name(f"'_Listas'!${letter}$2:${letter}${max(2,len(values)+1)}")
    def mapping(self,groups,label):
        names=[(key,self.values(values,str(key))) for key,values in groups.items()]
        self.column+=2;column=self.column-1
        self.text(1,column,label);self.text(1,column+1,'Lista correspondiente')
        for row,(key,name) in enumerate(names,2):self.text(row,column,key);self.text(row,column+1,name)
        return self.name(f"'_Listas'!${get_column_letter(column)}$2:${get_column_letter(column+1)}${max(2,len(names)+1)}")
    def dropdown(self,sheet,column,formula,required=False,strict=True):
        validation=DataValidation(type='list',formula1=formula,allow_blank=not required,
            showDropDown=False,showErrorMessage=strict,errorStyle='stop',showInputMessage=True)
        validation.errorTitle='Valor no válido';validation.error='Selecciona una opción de la lista. Revisa primero el campo del que depende.'
        validation.promptTitle='Selecciona un valor';validation.prompt='Las opciones corresponden al catálogo al descargar la plantilla. Consulta la hoja Instrucciones.'
        sheet.add_data_validation(validation);validation.add(f'{column}2:{column}{LIMIT}')
        return validation
    def dependent(self,sheet,column,parent,groups,required=False,strict=True):
        mapping=self.mapping(groups,'Correspondencias '+sheet.title+' '+column)
        formula=f'INDIRECT(IFERROR(VLOOKUP(${parent}2,{mapping},2,FALSE),"{self.empty}"))'
        self.dropdown(sheet,column,formula,required,strict)
        if strict:
            check=f'AND(${column}2<>"",COUNTIF({formula},${column}2)=0)'
            sheet.conditional_formatting.add(f'{column}2:{column}{LIMIT}',FormulaRule(formula=[check],fill=PatternFill('solid',fgColor='FEE2E2')))
    def instructions(self,rows,notes=()):
        sheet=self.book.create_sheet('Instrucciones')
        sheet.append(['Hoja','Campo','Obligatorio','Indicaciones de carga','Ejemplo'])
        for row in rows:sheet.append(row)
        general=[
            'Completa solo las hojas de datos. Conserva sus nombres y todos los encabezados, incluso los campos opcionales.',
            'Máximo 5.000 filas de datos por hoja y 5 MB por archivo. No agregues fórmulas a los campos de carga.',
            'Descarga nuevamente la plantilla si cambian los catálogos de la plataforma. Las listas representan las opciones existentes al descargar.',
            'Después de cambiar un campo principal, vuelve a seleccionar su campo dependiente. Si una comuna o subcategoría anterior ya no corresponde, se resalta en rojo.',
            'Las listas ayudan a completar el archivo; la plataforma valida todas las filas antes de permitir confirmar la carga.',
            *notes]
        for index,note in enumerate(general,1):sheet.append(['General',f'Regla {index}','',note,''])
        for cell in sheet[1]:cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='0079C8')
        for cells in sheet.iter_rows(min_row=2):
            for cell in cells:
                cell.alignment=Alignment(wrap_text=True,vertical='top')
                if isinstance(cell.value,str):cell.data_type='s'
            sheet.row_dimensions[cells[0].row].height=56
        for column,width in zip('ABCDE',[20,34,20,95,35]):sheet.column_dimensions[column].width=width
        sheet.freeze_panes='A2';sheet.auto_filter.ref=sheet.dimensions
        sheet.sheet_view.showGridLines=False
        self.lists.sheet_state='hidden'
        self.book._sheets.remove(self.lists);self.book._sheets.append(self.lists)


def sorted_names(values):return sorted(values,key=lambda v:str(v).casefold())
def product_template(book,sheet,state):
    from catalog_excel import COLUMNS
    guide=Guide(book);catalog=state['catalog'];categories=catalog['categories']
    for col,values in [('A',sorted_names(catalog['brands'])),('B',sorted_names(categories)),('G',['Individual','Pack 2x','Pack 3x','Pack 4x','Pack 5x']),('H',['gramos','ml','unidad'])]:
        guide.dropdown(sheet,col,guide.values(values,col+' Productos'),True)
    guide.dependent(sheet,'C','B',{key:sorted_names(categories[key]) for key in sorted_names(categories)},True)
    for column in ('F','P'):sheet.column_dimensions[column].number_format='@'
    definitions=[
        ('Sí','Selecciona una marca o submarca creada en Configuración.','Dove'),
        ('Sí','Selecciona una categoría del catálogo.','Cuidado personal'),
        ('Sí','Elige una subcategoría de la categoría de esta misma fila.','Desodorantes'),
        ('Sí','Nombre del producto. Hasta 180 caracteres.','Desodorante individual'),
        ('No','Texto libre de hasta 2.000 caracteres.','Presentación de 150 ml'),
        ('Sí','Texto único, hasta 80 caracteres. Conserva ceros iniciales. Un SKU existente actualiza ese producto.','000123'),
        ('Sí','Elige Individual o Pack 2x, Pack 3x, Pack 4x o Pack 5x.','Individual'),
        ('Sí','Selecciona gramos, ml o unidad.','ml'),
        ('Sí','Cantidad del formato de venta: mayor a 0 y hasta 1.000.000. En unidad debe ser un entero.','150'),
        ('Sí','Alto en centímetros, mayor a 0 y hasta 1.000.000.','18'),
        ('Sí','Espesor en centímetros, mayor a 0 y hasta 1.000.000.','5'),
        ('Sí','Ancho en centímetros, mayor a 0 y hasta 1.000.000.','6'),
        ('No: calculado','Deja vacío. La plataforma calcula alto × ancho × espesor. No necesitas escribir una fórmula.',''),
        ('No','Precio en pesos chilenos, entre 0 y 1.000.000.000. Vacío significa sin precio.','4990'),
        ('No: calculado','Deja vacío. Se calcula con precio, cantidad y formato de venta.',''),
        ('No','Texto, hasta 80 caracteres. Conserva ceros iniciales.','0007801234567')]
    guide.instructions([['Productos',header,*definition] for header,definition in zip(COLUMNS,definitions)],['Las fotografías se cargan en la ficha del producto; la importación conserva las fotografías existentes.'])


def pdv_template(book,sheet,state,regions):
    from store_excel import COLUMNS
    guide=Guide(book)
    guide.dropdown(sheet,'C',guide.values(state['pdvTypes'],'Tipos de PDV'),True)
    guide.dropdown(sheet,'E',guide.values([r['name'] for r in regions],'Regiones de norte a sur'),True)
    guide.dependent(sheet,'F','E',{r['name']:[c['name'] for c in r['communes']] for r in regions},True)
    guide.dropdown(sheet,'I',guide.values(['Activo','Inactivo'],'Estados PDV'),True)
    sheet.column_dimensions['A'].number_format='@'
    definitions=[
        ('Sí','Código único como texto. Un código existente actualiza el PDV. Conserva ceros iniciales.','000123'),
        ('Sí','Nombre del local. Hasta 120 caracteres.','Salcobrand Centro'),
        ('Sí','Selecciona un tipo creado en Configuración, Tipos de punto de venta.','Farmacia'),
        ('No','Texto libre de hasta 2.000 caracteres.','Local del centro'),
        ('Sí','Selecciona la región. El listado sigue el orden administrativo de norte a sur.','Metropolitana de Santiago'),
        ('Sí','Selecciona primero la región de esta fila. La lista muestra únicamente sus comunas, de A a Z. Al cambiar región debes elegir nuevamente la comuna.','Santiago'),
        ('Sí','Dirección del local, hasta 200 caracteres.','Calle principal 123'),
        ('Sí','Nombre del encargado como texto libre, hasta 120 caracteres; no crea una cuenta de usuario.','María Pérez'),
        ('Sí','Selecciona Activo o Inactivo.','Activo')]
    guide.instructions([['PDV',header,*definition] for header,definition in zip(COLUMNS,definitions)],['La carga procesa solo la hoja PDV. Las góndolas y sus distribuciones se asignan desde la ficha del punto de venta.'])


def people_template(book,sheet,stores):
    from people_excel import COLUMNS
    from people_service import STATUSES
    from profiles import PROFILE_NAMES
    guide=Guide(book)
    for column,values,required in [('G',STATUSES,True),('I',list(PROFILE_NAMES.values()),True),('K',stores,False)]:
        guide.dropdown(sheet,column,guide.values(values,'Personas '+column),required)
    for column in ('H','K'):sheet.column_dimensions[column].number_format='@'
    definitions=[
        ('No','Nombres, hasta 100 caracteres.','María'),('No','Apellido paterno, hasta 80 caracteres.','Pérez'),('No','Apellido materno, hasta 80 caracteres.','González'),
        ('Sí','Email válido y no asociado a otra persona. Se usa también para iniciar sesión al habilitar el acceso.','maria@example.cl'),
        ('No','Fecha de alta como AAAA-MM-DD o fecha de Excel.','2026-12-05'),
        ('Condicional','Se usa solo con estado De baja. No puede ser anterior a la fecha de alta.','2026-12-31'),
        ('Sí','Elige Vigente, Suspendido o De baja.','Vigente'),
        ('Sí','De 3 a 80 caracteres: letras, números o . @ + - _. Se guarda en minúsculas. Identifica la ficha existente.','maria.perez'),
        ('Sí','Selecciona Administrador, Analista, Reponedor o Superusuario.','Reponedor'),
        ('No','Cargo como texto libre, hasta 120 caracteres.','Reponedor'),
        ('No','Selecciona un código de PDV existente. Esta columna admite un PDV por fila. Para varias asignaciones utiliza Editar usuario.','000123')]
    guide.instructions([['Personas',header,*definition] for header,definition in zip(COLUMNS,definitions)],['La carga crea o actualiza fichas; no crea contraseñas ni habilita automáticamente el acceso. Habilita la cuenta desde Editar usuario.',
        'El rol, estado y PDV de cuentas que ya tienen acceso deben modificarse en su ficha, no mediante carga masiva.'])


def classification_template(book,state,products):
    guide=Guide(book);catalog=state['catalog'];categories=catalog['categories']
    brand=guide.values(sorted_names(catalog['brands']),'Submarcas');category=guide.values(sorted_names(categories),'Categorías')
    cat=book['Catalogo'];assign=book['Asignaciones']
    guide.dropdown(cat,'A',brand,True,False);guide.dropdown(cat,'B',category,True,False)
    guide.dependent(cat,'C','B',{key:sorted_names(categories[key]) for key in sorted_names(categories)},True,False)
    guide.dropdown(cat,'D',guide.values(['Sí','No'],'Marca propia'))
    guide.dropdown(assign,'A',guide.values([p['sku'] for p in products],'SKU existentes'),True)
    guide.dropdown(assign,'B',category,True,False)
    guide.dependent(assign,'C','B',{key:sorted_names(categories[key]) for key in sorted_names(categories)},True,False)
    guide.dropdown(assign,'D',brand,False,False);assign.column_dimensions['A'].number_format='@'
    guide.instructions([
        ['Catalogo','Submarca','Sí','Elige una submarca existente o escribe una nueva. Una submarca se asocia a una única subcategoría.','Marca nueva'],
        ['Catalogo','Categoría','Sí','Elige una categoría existente o escribe una nueva para incorporarla al catálogo.','Cuidado personal'],
        ['Catalogo','Subcategoría','Sí','Elige una subcategoría de la categoría o escribe una nueva relación.','Desodorantes'],
        ['Catalogo','Marca propia','No','Selecciona Sí o No. Vacío equivale a No. Sí añade la marca al listado de marcas propias.','No'],
        ['Asignaciones','SKU','Sí','Selecciona el SKU de un producto ya creado. Se conserva como texto; no crea productos nuevos.','000123'],
        ['Asignaciones','Categoría','Sí','Selecciona una categoría existente o escribe una que estés creando en Catalogo en este mismo archivo.','Cuidado personal'],
        ['Asignaciones','Subcategoría','Sí','Debe pertenecer a la categoría de la fila y existir en la plataforma o declararse en Catalogo.','Desodorantes'],
        ['Asignaciones','Submarca','No','Selecciona una submarca existente o declarada en Catalogo. Vacío conserva la submarca actual del producto.','Marca nueva']],
        ['Puedes completar una o ambas hojas: primero se valida Catalogo y después Asignaciones. Referencias es informativa y no se importa.',
         'En Catalogo y Asignaciones las listas de clasificación son sugerencias del catálogo descargado: permiten escribir nuevas relaciones declaradas en Catalogo. SKU y Marca propia sí usan listas cerradas.',
         'Las dimensiones, precios, fotografías e historial de mediciones de los productos se conservan.'])
