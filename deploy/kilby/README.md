# Salcobrand en Kilby

El frontend Next.js se compila con Node 20 como exportación estática. Nginx sirve
el portal y envía las rutas de API y las páginas del piloto al servicio privado
FastAPI. PostgreSQL 18 guarda los registros y el disco `/data` guarda las fotos.
El análisis utiliza el adaptador remoto existente.

Los servicios usan 1,5 CPU y 2,5 GB de memoria en conjunto. PostgreSQL Starter
agrega 0,5 CPU y 0,5 GB. El disco de la API y el de PostgreSQL tienen 5 GB cada uno.
Los servicios se ejecutan con una instancia y los despliegues se inician manualmente.

## Preparación

Publicar los archivos versionados del proyecto en el repositorio autorizado y
conectarlo a Kilby mediante su GitHub App. Mantener las claves y los archivos de
`.local` en el equipo del operador.

Crear una copia de los datos con contraseñas nuevas para las cuentas exportadas.
El archivo de contraseñas se entrega por un canal privado al responsable.

```powershell
python deploy/kilby/data_bundle.py export --source .local/capture-dev --output .local/kilby/salcobrand-snapshot.tar.gz --credentials-file .local/kilby/account-passwords.json
```

Configurar `KILBY_API_KEY`, `NEURAVISION_REMOTE_URL` y el acceso del servidor de
análisis en el entorno del operador. El adaptador admite el usuario y contraseña
actuales o `INTEGRATION_NEURAVISION_KEY` con la organización vinculada desde la
consola interna. La clave de Kilby autoriza administrar el alojamiento.

```powershell
python deploy/kilby/provision.py --installation 182704154 --repo cristhian-netizen/Salcobrand --branch main --snapshot .local/kilby/salcobrand-snapshot.tar.gz
```

El aprovisionamiento conserva sus identificadores y secretos en
`.local/kilby/deployment-state.json`. Se puede repetir para continuar la creación.
Las respuestas mostradas contienen identificadores y estados.

## Transferencia inicial

Cuando ambos servicios estén `live`, enviar el archivo comprimido por HTTPS a
`/api/bootstrap` del portal con `Authorization: Bearer <bootstrap_token>` del
estado privado. El receptor verifica el SHA-256 del archivo, su manifiesto y la
integridad SQLite antes de restaurarlo. Luego termina y arranca la aplicación.
El migrador copia las 26 tablas a PostgreSQL en una transacción y conserva los
identificadores de productos, PDV, estructuras, revisiones y lecturas. Al reiniciar,
el disco conserva la copia y el marcador PostgreSQL evita repetir la importación.

Comprobar inicio de sesión, las cinco cuentas y sus permisos, los 82 productos,
PDV-001 y sus estructuras, las cinco lecturas, fotos y zoom, planogramas,
configuración y descargas. Registrar el conteo de cada tabla y probar una captura
con el proveedor antes de conectar el dominio definitivo.

## Neuravision en Kilby (análisis)

Con `NEURAVISION_ANALYSIS_BACKEND=kilby` el análisis usa la API de Neuravision en Kilby
(`https://ai.kilby.neuramorphic.ai/v1/neuravision`) en vez del motor remoto con usuario y
contraseña. Kilby mide y factura cada foto analizada al espacio de trabajo: la app no envía
telemetría propia. La clave `kai_…` la ingresa un Administrador en **Administración → APIs**
(se guarda cifrada; nunca vuelve al navegador) o se define como variable secreta
`NEURAVISION_API_KEY`. Sin clave el análisis no se ejecuta.

Variables: `KILBY_NEURAVISION_URL` (opcional), `KILBY_NEURAVISION_CATALOG` (solo si el espacio
tiene más de un catálogo), `KILBY_NEURAVISION_TIMEOUT_S` (600) e `INTEGRATIONS_SECRET_KEY`
(recomendada, 32+ caracteres aleatorios; si falta, el cifrado deriva de `SESSION_SECRET` y rotar
`SESSION_SECRET` obliga a reingresar las claves). Volver al motor anterior: cambiar
`NEURAVISION_ANALYSIS_BACKEND` a `remote` y redesplegar; no hay cambio automático entre motores.

«Entrenar en Kilby» (Revisión para entrenamiento) depende de la API de catálogos y
entrenamientos de Kilby, que aún no está desplegada, y de una clave con el permiso
«Manage catalogs and trainings».

## Operación

Solicitar un respaldo PostgreSQL antes de un cambio de versión. Los archivos del
disco necesitan su propia copia, además del respaldo de la base. Un despliegue de
la API detiene brevemente su única instancia para volver a montar el disco.

`APIS_STORE=memory` mantiene el comportamiento del portal local para la API v1
de claves externas. Sus claves y contadores son temporales. El portal usa las
cuentas persistidas en PostgreSQL. La migración de clientes externos de la API v1
requiere configurar su almacenamiento persistente y verificar sus consumidores.

### Reinicio de datos operacionales (una sola vez)

Para partir el piloto con fotos reales: definir `MAINTENANCE_WIPE_OPERATIONAL=<token>`
(cualquier texto nuevo, por ejemplo `piloto-fotos-reales-2026-11-19`) y redesplegar la API.
Al arrancar, si el token difiere del registrado en `meta.operational_wipe_token`, se borran
en una transacción las mediciones y todo lo derivado (lecturas con sus detalles/revisiones/
alertas, trabajos de análisis, acciones de stock, quiebres de proveedor, shadow runs, fotos
por enlace y sus solicitudes, etiquetas y sugerencias de entrenamiento, entrenamientos Kilby)
y se vacían `uploads/`, `kilby-crops/` y `thumbs/` del disco de datos. Los maestros no se
tocan: cuentas/personas, locales y PDV, infraestructura, productos y sus fotos, planogramas,
configuración, integraciones, enlaces de captura, estado de sincronización con Kilby, ámbitos
de planograma y el registro de actividad. El token queda registrado, así que reinicios y
redespliegues con el mismo valor no vuelven a borrar; conviene retirar la variable después.
El conteo por tabla queda en el log con prefijo `[maintenance]`.


## Planogramas compartidos entre PDV

El maestro contiene el PDF/imagen, posiciones y una única subcategoría; la categoría
se obtiene del catálogo. Guardar el maestro no asigna automáticamente nuevos PDV.
«Asignar a PDV» abre la selección múltiple con región, comuna, tipo de PDV,
categoría y subcategoría. Los dos últimos filtros consultan las referencias
actuales de los locales; «Todas» incluye locales sin referencia. La selección
se conserva al cambiar filtros. La selección del país incluye los PDV activos,
sin exigir un tipo de góndola en el modal.

Primero se revisa el resumen. Si otra referencia activa ocupa el mismo PDV,
categoría, subcategoría y tipo, se requiere confirmar su reemplazo. Las
asignaciones se administran por PDV, sin selector de tipo de góndola. Las
relaciones por tipo que ya existen se conservan para los locales retenidos; los
PDV nuevos reciben una asignación general. Al desmarcar un PDV se retiran todas
sus relaciones con ese planograma. Las referencias específicas existentes
prevalecen sobre las generales. Los cambios concurrentes se rechazan por versión.

La actualización crea tablas aditivas y deriva una sola vez las asignaciones
anteriores, conservando los tipos de góndola vinculados. Desasignar no vuelve a
sembrar las relaciones antiguas. Los registros anteriores con varias
subcategorías se conservan para consulta/captura; deben clasificarse en una sola
antes de usar la nueva asignación. No se actualizan lecturas ni fotos históricas.
Cada captura nueva congela la referencia seleccionada en su solicitud.


## Cuentas: identificadores y contraseñas

El acceso admite nombre de usuario o el email registrado por el administrador,
sin distinguir mayúsculas y conservando siempre el usuario canónico en la sesión,
los permisos y la autoría. Los emails y usuarios no pueden colisionar con otra
cuenta. Las coincidencias ambiguas heredadas se rechazan, sin elegir una cuenta.
Una ficha sin acceso habilitado no permite entrar por ninguno de sus identificadores.

Solo Nombre de usuario, Email, Rol y Estado son obligatorios en la ficha. Los
antecedentes personales, fechas y PDV son opcionales. Analista/Reponedor sin PDV
mantienen un ámbito vacío. Habilitar una cuenta exige definir una contraseña de
8 a 512 caracteres, una mayúscula y un número; la misma regla se aplica al cambio
y restablecimiento. No se modifican las contraseñas ya registradas.

La carga de personas admite solo los cuatro encabezados obligatorios o la
plantilla completa. Las columnas opcionales omitidas conservan sus datos en las
fichas existentes y la importación no crea cuentas ni concede PDV automáticamente.


## Presentación comercial del producto

Crear/Editar producto usa «Tipo de display»: Individual, Pack 2x, Pack 3x, Pack 4x
o Pack 5x. El formato de venta admite gramos, ml y unidad; en unidad la cantidad
es un entero positivo. El precio por unidad es precio/cantidad, mientras que
kg/litro conservan la conversión precio*1000/cantidad. No se infiere la cantidad
a partir del display del pack.

Los datos anteriores Envasado/a granel no se reclasifican automáticamente. Al
editar esos productos, el formulario solicita elegir su display. La API y las
plantillas anteriores siguen aceptando sus valores para mantener compatibilidad.
Las nuevas plantillas exportan «Tipo de display» y «Precio por kg/litro/unidad
(CLP)»; la importación acepta también los encabezados anteriores.


## Paleta Salcobrand y detalle de mediciones

La paleta usa azul #0074C8 en acciones y navegación activa, celeste #06A7E2
como apoyo, magenta #C90188 en destacados, superficies blancas, fondo #F5F5F5
y textos #333333. El verde de Neuravisión se conserva en su marca y los colores
semánticos de estado siguen representando éxito, advertencia y rechazo.
La identidad del cliente se actualiza mediante la consola interna: primaryColor,
sidebarColor y colores de tipografía; no se modifica la conexión del modelo.

El detalle compartido abre con las cuatro métricas de exhibición, planograma,
caras e incertidumbre; después presenta hallazgos, fotos y tablas. La revisión
queda al final y mantiene sus permisos originales. Mediciones abre el mismo
modal que Inicio/Alertas/Dashboards, sin perder los filtros al cerrarlo. Los
enlaces directos anteriores siguen usando el mismo detalle compartido.


## Desglose del puntaje de exhibicion

La respuesta de cada lectura incluye standards.breakdown, calculado en el backend
con los mismos valores y pesos que overall_score. Expone componentes, entradas,
pesos base/efectivos, aportes, valor previo al redondeo y rangos de clasificacion.
Los componentes sin datos se excluyen; los ceros participan. La interfaz compartida
de Escanear y Mediciones muestra el desglose sin recalcular el puntaje ni alterar
las detecciones. La confianza y el cumplimiento de planograma se explican aparte.


## Guía audiovisual del Reponedor

Ayuda y soporte está habilitado para Reponedor. Su primer bloque contiene un
video ilustrativo en español con nueve capítulos, narración, subtítulos WebVTT,
transcripción, enlaces a módulos autorizados y avance local por cuenta/cliente.
No se conceden permisos de administración, revisión, entrenamiento o dashboards.

El material versionado vive en web/public/help/replenisher y sus capítulos en
web/modules/help/replenisher-onboarding.json. El MP4 usa H.264/AAC con faststart;
Nginx sirve MP4, PNG y WebVTT con sus tipos correctos y permite búsquedas por rango.
Los datos mostrados son ejemplos; reproducir el tutorial no envía fotos al modelo.

El guion fue preparado con Gemini 3.1 Pro y la voz con Gemini 2.5 Pro TTS. La clave
se utilizó solo durante la producción y no forma parte del código ni del runtime.
Para actualizar el material, incrementar la versión de archivos y metadatos, y
mantener alineados capítulos, subtítulos y duración real del video.
