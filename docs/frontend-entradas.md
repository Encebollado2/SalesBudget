> Documento histórico de la fase temporal. La implementación vigente está en [frontend-integracion-sprint2.md](frontend-integracion-sprint2.md).

# Frontend: preparación de entradas del presupuesto

> Actualización: el flujo incluye participación automática y vista previa de
> proyecciones/resultados. Consulta [frontend-vista-previa.md](frontend-vista-previa.md).
> El contenido siguiente documenta la fase anterior.

Avance de Sprint 2 sobre `feature/frontend` (base e18b172). Esta versión
permite introducir y validar borradores, no registrar ventas en PostgreSQL.

## Pantallas
- `/preparar-presupuesto/#historicos`: períodos históricos y unidades.
- `/preparar-presupuesto/#lineas`: nombre, participación y precio por línea.
- Desde el listado de escenarios, «Preparar datos» selecciona ese escenario.
- La vista GET requiere sesión y permisos globales de consulta y edición de
  escenario. El filtrado por asignación usuario-empresa y permisos específicos
  de ventas/líneas deberá integrarse cuando esté disponible el backend.
- No se alteran modelos, migraciones, motor matemático, API ni autenticación.
- No hay guardado, llamadas API, almacenamiento local ni cálculo ficticio.
  Ambas pestañas comparten borradores en memoria; al cambiar de escenario o
  salir se solicita confirmación si fueron editados. Recargar los pierde.

## Correspondencia de datos prevista
- Histórico: fecha de inicio (ISO AAAA-MM-DD) y unidades enteras no negativas.
  El motor usa las claves `periodo_inicio` y `unidades`.
- Línea: nombre, participación y precio; el orden visual establece el orden
  de entrega al servicio de distribución. Los porcentajes y el precio
  admiten coma o punto decimal, y se validan con enteros exactos en centésimas.
  El contrato del servicio usa `nombre`, `participacion` y `precio`.
- El editor de históricos utiliza el período real del escenario. Admite las
  convenciones del motor para semanal (lunes), mensual, trimestral y anual;
  el semanal aparecerá al habilitarlo en el modelo de escenarios.
- Los límites de unidades, nombre y precio siguen el servicio existente
  (BIGINT no negativo, nombre hasta 100 caracteres, NUMERIC(12,2) positivo).
  Confirmar estos límites con Marianela antes de persistir.
- Los históricos requieren cinco períodos consecutivos sin duplicados y
  las participaciones suman exactamente 100 % para considerar el borrador
  válido. Completar última participación es una acción explícita del usuario.
  No confundir el porcentaje restante con el remanente de unidades del motor.
- La presentación no impone contratos REST nuevos. La futura integración
  necesita los endpoints, permisos por empresa, migraciones y validación
  definitiva del backend. Las validaciones del navegador nunca sustituyen
  las del servidor.

## Pruebas
```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test -v 2
```

Ocho pruebas adicionales cubren sesión, edición, escenario, ausencia de
registros, enlace, escenario inexistente y ausencia de escritura.
La suite completa pasó 124 pruebas en SQLite aislado. Repetir en PostgreSQL.

Prueba visual: elegir un escenario mensual; colocar 2027-01-01 como primera
fecha; completar fechas; introducir 850, 920, 980, 1040 y 1120 unidades;
validar. El total debe ser 4910 y los períodos deben ser consecutivos.
En líneas crear Damas 45% / USD 38, Caballeros 35% / USD 45 y Niños /
USD 28; completar última participación (20%), validar y verificar 100%.
Probar también fechas duplicadas, cantidades negativas, precios cero,
porcentajes que no sumen 100%, quitar y añadir filas, cambio de pestaña,
cambio de escenario y un ancho móvil de 393 px. No se guardan estos datos.
