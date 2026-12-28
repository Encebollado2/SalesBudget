# Integración del frontend con las APIs reales — Sprint 2

Base: frontend `9491786` y develop `f68afe8` (PR #11).

## Pantallas y responsabilidades

Se conserva la identidad visual, la navegación y el diseño adaptable de las cuatro
pantallas de presupuesto. `/preparar-presupuesto/` usa el escenario seleccionado y
las rutas REST resueltas por Django. No persiste borradores en el navegador ni
calcula nuevamente el presupuesto. Los resultados, coeficientes, sumatorias,
proyecciones y ventas brutas provienen de los servicios existentes de backend.
Se elimina la vista previa transitoria y sus pruebas, sustituidas por pruebas
de integración con los endpoints definitivos.

| Operación | API |
| --- | --- |
| Consultar empresa y escenario | GET /api/empresas/{id}/ y /api/escenarios/{id}/ |
| Leer/reemplazar históricos | GET/PUT /api/escenarios/{id}/historicos/ |
| Leer/reemplazar líneas | GET/PUT /api/escenarios/{id}/lineas/ |
| Listar/generar cálculo | GET/POST /api/escenarios/{id}/calculos/ |
| Consultar cálculo y resumen | GET /api/calculos/{id}/ y /api/calculos/{id}/resumen/ |

El guardado es explícito por pestaña, incluye `revision_entradas` y utiliza la
revisión retornada por cada PUT. Los campos vacíos de las filas de preparación no
se envían. Se permite guardar datos parciales, pero el backend decide si cumplen
todos los requisitos para generar un cálculo. Porcentajes manuales y unidades
vendidas son modos mutuamente excluyentes; la participación automática mostrada
antes de guardar es orientativa, los porcentajes retornados por el servidor son
la referencia persistente. Las cantidades enteras de gran tamaño se conservan
exactas con BigInt y los precios se representan como decimales en texto.

## Seguridad y coordinación

La web existente usa la sesión de Django. Se añade exclusivamente
`SessionAuthentication` a `BasePresupuestoView`, después de
`TokenConExpiracionAuthentication`, para que la web del mismo origen pueda consumir
las APIs sin crear ni almacenar tokens en JavaScript. Las peticiones de escritura
de la sesión requieren CSRF. No se modifica el contrato del token móvil ni los
endpoints de login/perfil/logout. Se mantienen los permisos de la API.

La pantalla y el dashboard aplican los filtros de empresas asignadas definidos por
el backend: administrador todas, analista asignadas con edición, gerente asignadas
en solo lectura. Los endpoints siguen validando permisos y alcance de cada objeto;
ocultar botones no es la medida de autorización.

## Conflictos e historial

- Los cambios no guardados bloquean la generación.
- El error 409 bloquea nuevas escrituras y ofrece recargar; no hay combinación ni
  reintento automático. Si una escritura tiene un resultado incierto, recargar
  permite verificar qué quedó guardado.
- Cada generación crea un cálculo; elegir uno anterior muestra sus datos
  originales, indicando si su revisión ya no está vigente. Un guardado de
  entradas no elimina los cálculos anteriores.
- Las etiquetas de moneda/unidad que retorna el resumen corresponden a la empresa
  actual según el contrato del backend; los cálculos conservan sus importes.
- La aplicación móvil en esta fase es la web adaptable, no una aplicación nativa.

## Validación

Ejecutar `manage.py check`, `manage.py migrate`,
`manage.py makemigrations --check --dry-run` y `manage.py test -v 2`.
El parche no agrega modelos ni migraciones. En el entorno local de verificación
se usa SQLite aislado; el equipo debe ejecutar las pruebas con PostgreSQL antes
de integrar la rama.

Caso control: 5 históricos mensuales consecutivos (840, 920, 1000, 1080, 1160);
horizonte 3; A 60 % a USD 25,50, B 40 % a USD 20,00. Proyecciones: 1240, 1320,
1400; total 3960; ventas brutas USD 92.268,00. Verificar que sobreviven a una
recarga, que se consulta el historial y que un segundo usuario no puede guardar
una revisión antigua ni modificar una empresa ajena.
