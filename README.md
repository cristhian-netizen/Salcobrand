# Salcobrand · NeuraVision

Portal migrado a Next.js, API FastAPI y PostgreSQL 18, alojado en Kilby.

Portal de validación desplegado en
https://salcobrand-web-qo18.apps.kilby.neuramorphic.ai

El código se mantiene en el repositorio privado
https://github.com/cristhian-netizen/Salcobrand, rama `main`.
Los despliegues de Kilby se inician manualmente después de validar cada cambio.

## Estructura

| Carpeta | Contenido |
| --- | --- |
| `web/` | Frontend principal Next.js y React, compilado con Node 20 |
| `app/backend/` | API, permisos, catálogos, infraestructura, mediciones, revisión y reportes |
| `app/frontend/` | Páginas y recursos del piloto de farmacia |
| `deploy/kilby/` | Contenedores, proxy, aprovisionamiento y transferencia inicial de datos |
| `scripts/` | Herramientas de migración y validación local |

## Servicios de Kilby

`salcobrand-web` sirve la exportación estática de Next.js y envía las solicitudes
de API al servicio privado `salcobrand-api`, bajo el mismo origen HTTPS.
La base `salcobrand` utiliza PostgreSQL 18. La API conserva las fotografías en
su disco persistente de 5 GB, montado en `/data`.

El análisis de imágenes usa actualmente la API de desarrollo de Salcobrand.
La conexión al proveedor productivo y el dominio definitivo requieren completar
su configuración y validación. Los datos importados proceden del entorno local
de migración, con sus mediciones de prueba.

Las cuentas y sus permisos se conservan en PostgreSQL. Las contraseñas generadas
para Kilby se entregan en el archivo privado del operador. El almacenamiento de
claves externas de la API v1 sigue configurado en memoria, según el entorno local
de origen. Su persistencia se configura antes de incorporar consumidores externos.

## Desarrollo

```powershell
git clone https://github.com/cristhian-netizen/Salcobrand.git
cd Salcobrand/web
npm ci
$env:SALCOBRAND_BACKEND_URL = 'http://127.0.0.1:8012'
npm run dev
```

Usar Node 20 y un backend local configurado con los datos privados de desarrollo.
La URL `SALCOBRAND_BACKEND_URL` selecciona el backend del proxy de Next.js.

Las variables, los respaldos, las fotografías y los archivos de contraseñas del
operador se guardan fuera del código versionado. El procedimiento de despliegue,
transferencia inicial y respaldo está en [deploy/kilby/README.md](deploy/kilby/README.md).

Los documentos `PROFILE-MIGRATION.md` y `MIGRATION-PARITY.md` registran el recorrido
y las comprobaciones de la migración anterior.

### Góndolas por PDV y validación de niveles

En Puntos de venta → Crear/Editar se puede nombrar cada góndola física y cambiar su tipo conservando su ID y sus lecturas. Los nombres son locales al PDV; el maestro de Infraestructura no cambia. El formulario guarda los nombres, cambios de tipo y cantidades en una transacción con control de versiones. Las capturas pendientes deben terminar o recuperarse antes de cambiar el tipo. En Escanear, cada opción identifica la góndola física por su nombre local y tipo; se mantienen la miniatura y las medidas del tipo.

Las nuevas mediciones registran los niveles configurados y los detectados por el motor antes de alinearlos al planograma. No se suman niveles de fotos superpuestas. Una diferencia, o la imposibilidad de verificar, aparece en el resultado y detalle de la medición. Solo recibe la validación su autor y, si el autor era reponedor al escanear, los analistas actualmente asignados a ese PDV. La API filtra esta información por destinatario; administrador y superusuario no reciben la alerta. No modifica la góndola ni bloquea automáticamente la medición. No se reconstruye evidencia previa de mediciones antiguas.

Cada fila de góndola del PDV admite además una categoría y una o varias subcategorías existentes en Configuración. El nombre sigue siendo texto libre, independiente de esa clasificación. Al cambiar la categoría en el formulario se vacían las subcategorías de esa fila. La selección se valida y guarda con el PDV de forma atómica, sin alterar otras góndolas ni el maestro G1/G2. Las capturas conservan una copia de la clasificación configurada en su contexto; las lecturas anteriores no se reescriben. La migración agrega `management_instances.classification_json` con valor vacío para las filas existentes.

### Capturas de góndolas consecutivas

En Crear/Editar PDV, cada góndola física puede tener una ubicación/conjunto de texto libre y una posición (1–10000) de izquierda a derecha. No se admiten dos góndolas activas en la misma posición de una ubicación del PDV. Las exhibiciones separadas se configuran con ubicaciones distintas. Los registros anteriores quedan sin ubicación y siguen disponibles para capturas individuales.

En Escanear se elige ubicación, góndola inicial y cantidad consecutiva. El tramo debe pertenecer al mismo PDV, compartir las subcategorías seleccionadas y tener posiciones sin huecos, niveles y profundidades iguales. Se pueden combinar anchos/tipos distintos si comparten esas medidas; el ancho se suma (hasta 30 m y 30 góndolas). El límite de fotos sigue siendo seis por medición. El backend valida de nuevo el tramo, bloquea capturas pendientes superpuestas y guarda una sola medición con una copia de cada góndola y su ubicación/medidas. No reparte artificialmente las detecciones entre sus miembros. Las góndolas maestras y las lecturas anteriores no cambian.

Los planogramas indican cuántas góndolas cubren (por defecto 1 para los existentes). Pueden coexistir referencias de la misma subcategoría/PDV para cantidades distintas. Al escanear un tramo múltiple, solo se muestran referencias asignadas que cubren esa cantidad y el usuario debe elegir expresamente la que representa el tramo; sin selección se identifican productos y caras sin calcular cumplimiento. No se repite automáticamente un planograma individual. Las posiciones de la referencia deben describir el tramo completo. Las mediciones conjuntas se identifican con `SB-SPAN-` y se excluyen de la selección de góndolas físicas y de los puntos pendientes de vincular en Infraestructura.

### Validación de disponibilidad por tipo de góndola

«Góndolas consecutivas» es una cantidad por distribución, separada de la posición física interna. Todas las filas del mismo tipo consumen el mismo inventario del PDV, aunque tengan categorías/subcategorías o ubicaciones diferentes. Por ejemplo, dos filas G1 de 3 unidades requieren 6 góndolas G1: con 4 disponibles se muestra el error y se bloquea Guardar; el administrador debe aumentar explícitamente el total o reducir la distribución. Una fila con varias subcategorías se cuenta una sola vez.

La API valida también la disponibilidad y la versión del inventario completo en una transacción. Las distribuciones utilizan IDs físicos existentes y las unidades adicionales creadas al aumentar el total; no multiplican una medición ni una góndola por subcategoría. Las posiciones de izquierda a derecha se organizan internamente al modificar la distribución. Las distribuciones sin cambios conservan sus posiciones y las lecturas anteriores mantienen su contexto original. Quitar una distribución libera sus unidades y conserva su historial. Las unidades aún disponibles no se representan como filas configuradas: se distribuyen con «Añadir distribución». Los clientes anteriores que envían instancias físicas mantienen su API existente.

### Escaneo por nombre de góndola

Después de elegir el PDV, Reponedor y Analista seleccionan «Nombre de góndola en este PDV». La lista se obtiene de las distribuciones con nombre configuradas en ese PDV. Un nombre único carga automáticamente tipo, ubicación, cantidad configurada, categoría y todas sus subcategorías. La cantidad inicial a escanear corresponde al tramo de esa distribución disponible dentro de los límites de captura; puede reducirse o elegirse otra posición inicial del mismo conjunto.

Si el nombre está repetido, se utilizan categoría y subcategoría para identificar su distribución. Si aún coinciden varias, el usuario elige explícitamente ubicación/tipo. Nunca se escoge silenciosamente la primera coincidencia. Las opciones están restringidas a los PDV autorizados y a los nombres seleccionados. La captura conjunta no incluye otra distribución adyacente con un nombre distinto. Las medidas manuales continúan disponibles, y una clasificación incompleta se puede completar para la medición. La API valida el nombre y la clasificación configurada al recibir una captura nombrada; los clientes anteriores conservan su API sin este parámetro opcional. No se modifican las distribuciones al escanear.


### Captura manual y tipos de referencia

«Otra», al final del selector de nombres de góndola del PDV, activa la captura manual. También puede activarse desde una distribución existente. Solo en ese modo se muestra el ancho por góndola, junto con la cantidad consecutiva, descripción libre, niveles y profundidades. El ancho total enviado al motor es ancho por unidad × cantidad (máximo 30 metros y 30 góndolas); se puede omitir el ancho. En modo manual no se muestra el selector de tipo ni su ficha: se ingresan directamente los datos de la góndola. No se modifica el inventario ni la configuración del PDV al escanear. La medición conserva una copia de la referencia y la descripción ingresada. Una captura manual múltiple usa su propio punto de captura y solo coteja un planograma explícito con igual cantidad de góndolas. Las peticiones de clientes anteriores sin los campos manuales nuevos mantienen su comportamiento.


### Góndolas descubiertas por captura manual

Una captura manual sin referencia física precargada genera una alerta para todos los analistas asignados a ese PDV, tanto en Inicio como en Alertas. Se usa la revisión habitual de la medición: rechazarla no crea inventario; aprobarla habilita una alerta administrativa. El administrador revisa autor, descripción, cantidad, ancho por unidad, niveles, profundidades y clasificación. Puede crear un tipo o elegir uno existente, indicar nombre y ubicación, y asignar la cantidad descubierta al PDV de origen y a otros PDV activos.

La incorporación requiere una aprobación vigente, está autorizada solo al administrador y es una única transacción con control de concurrencia: crea identidades físicas nuevas (sin reactivar unidades retiradas), incrementa el inventario, y vincula únicamente la medición aprobada al punto físico o tramo correspondiente. El nombre registrado se muestra en el detalle; la evidencia, fecha, autor, puntaje, clasificación y dimensiones originales no se reescriben. El contexto conserva la procedencia y una auditoría registra la incorporación. Las alertas se consultan desde el servidor y se actualizan cada 30 segundos o al volver a la pestaña. No se envían correos.


### Concordancia de plantillas y descargas

Las vistas previas de Productos, PDV y Personas reciben del backend la misma definición de campos y encabezados usada para generar sus plantillas. La acción Crear/Actualizar es una columna adicional de validación y las vistas previas conservan el límite de 20 filas, indicado en pantalla. Clasificación separa Catalogo y Asignaciones y muestra Submarca y Marca propia donde corresponde. El Excel de Productos conserva SKU y códigos de barras como texto y respeta búsqueda, submarca, categoría y subcategoría de la tabla de origen.

El Excel de PDV mantiene PDV y Gondolas, y añade Distribuciones con los nombres por local, tipos, ubicaciones, cantidad consecutiva, clasificación y dimensiones. Las hojas de góndolas son informativas; la importación continúa procesando únicamente PDV. Las descargas de rechazos de Dashboards usan la misma agrupación y columnas que las tablas junto a sus botones. El Excel individual de medición incorpora indicadores, desglose del puntaje, hallazgos, datos de captura, productos detectados, comparación con planograma, reposición y capacidad teórica por dimensiones, usando los resultados visibles del mismo detalle y conservando la fecha/hora de Chile en la hoja resumen.


### Plantillas de carga guiadas

Las plantillas de Productos, PDV, Personas y Clasificación incluyen Instrucciones con obligatoriedad, indicaciones y ejemplo para cada campo. Las listas nativas de Excel se alimentan de una hoja auxiliar oculta (_Listas) con el catálogo vigente al descargar, sin macros ni conexiones externas. Región → Comuna y Categoría → Subcategoría se resuelven por fila con rangos con nombre; una selección dependiente que queda fuera de catálogo se resalta tras cambiar su campo principal. La persona debe elegir nuevamente la comuna o subcategoría, pues el archivo no borra datos automáticamente. Las listas se extienden de la fila 2 a la 5.001.

Clasificación permite escribir marcas, categorías y subcategorías nuevas en Catalogo y usarlas en Asignaciones; por eso sus listas de clasificación son sugerencias. SKU y Marca propia son listas cerradas. Las otras plantillas usan los catálogos existentes. Si cambian los catálogos, descarga nuevamente la plantilla. Las hojas auxiliares no se importan y las validaciones del servidor continúan siendo obligatorias en la vista previa y confirmación.
