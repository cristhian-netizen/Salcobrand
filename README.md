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
