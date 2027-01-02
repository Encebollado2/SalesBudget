# Reportes PDF – SalesBudget (Sprint 3)

Tarea S3-01: estructura, permisos y contratos REST de los dos reportes PDF.
Responsables: Marianela (backend) y Brayan (revisión de API). Estado: **aprobada por Brayan (01/01/2027) e implementada** (S3-02, S3-03 y S3-04).

## 1. Idea general

- Los reportes **no calculan nada de nuevo**: leen un cálculo ya guardado
  (`Calculo`, `PeriodoProyectado`, `LineaCalculo`, `Distribucion`).
- Se reutilizan los servicios del Sprint 2: `detalle_calculo(calculo)` y `resumen_calculo(calculo)`.
- Un reporte siempre corresponde a **un cálculo** (por su `id`), así coincide con lo que se ve en pantalla.
- Si el cálculo está desactualizado (`vigente = false`), el PDF se genera igual, pero muestra el aviso
  “Cálculo desactualizado: los datos del escenario cambiaron después de este cálculo”.
- Biblioteca: **ReportLab** (solo Python; funciona en Windows sin instalar programas extra
  y dibuja gráficos dentro del PDF). Se agrega a `requirements.txt`.

## 2. Reporte ejecutivo (para el gerente)

Objetivo: que el gerente vea el resultado y decida, sin el procedimiento matemático. 1 o 2 páginas.

| Sección | Contenido |
|---|---|
| Encabezado | Empresa, escenario, tipo de período, horizonte, n.º de cálculo, fecha del cálculo, estado (vigente o desactualizado) |
| Indicadores | Unidades proyectadas · Ventas brutas totales · Variación por período (b) · Línea con más ventas brutas |
| Crecimiento | Primer período proyectado frente al último histórico: (proyectado − histórico) ÷ histórico × 100 |
| Gráfico 1 | Barras: históricos y proyección por período |
| Gráfico 2 | Barras: ventas brutas por línea de producto |
| Tabla resumen | Período, unidades y ventas brutas, con total |
| Pie de página | Usuario que lo generó, fecha de generación, “SalesBudget” |

Ejemplo con Calzados Andinos: 3 960 pares · USD 152 262,00 · +80 pares por mes ·
línea líder Damas (USD 67 716,00) · crecimiento (1 240 − 1 170) ÷ 1 170 = +5,98 %.

## 3. Reporte empresarial (reporte final del presupuesto)

Objetivo: documento completo del presupuesto de ventas, equivalente al Excel del caso.

| N.º | Sección | Contenido |
|---|---|---|
| 1 | Datos generales | Empresa, unidad de medida, moneda, escenario, tipo de período, horizonte, n.º y fecha del cálculo, revisión, estado |
| 2 | Ventas históricas | Tabla: período, inicio del período y unidades |
| 3 | Mínimos cuadrados | Tabla X, Y, X², XY e Y estimada; sumatorias (n, ΣX, ΣY, ΣX², ΣXY); fórmulas de b y a con los valores reemplazados; ecuación Y = a + bX; R² |
| 4 | Proyecciones | Tabla: X, inicio del período, valor estimado y unidades redondeadas |
| 5 | Líneas de producto | Nombre, participación (%) y precio |
| 6 | Distribución | Por período y línea: unidades y ventas brutas (unidades × precio) |
| 7 | Resumen | Totales por línea y por período; total de unidades y de ventas brutas |
| — | Gráfico | Históricos y proyección (el mismo del reporte ejecutivo) |
| — | Pie de página | Usuario, fecha de generación y número de página |

Fórmulas que se muestran (las mismas del motor):

- b = (n·ΣXY − ΣX·ΣY) ÷ (n·ΣX² − (ΣX)²)
- a = (ΣY − b·ΣX) ÷ n

## 4. Permisos de descarga

| Reporte | Administrador | Analista | Gerente |
|---|---|---|---|
| Ejecutivo | Sí, todas las empresas | **No (403)** | Sí, empresas asignadas |
| Empresarial | Sí, todas las empresas | Sí, empresas asignadas | Sí, empresas asignadas |

- Cálculo de una empresa no asignada: **404** (igual que en el Sprint 2).
- Sin sesión o token: **401**.

## 5. Endpoints

| Método | Ruta | Respuesta correcta |
|---|---|---|
| GET | `/api/calculos/{id}/reportes/ejecutivo/` | 200, PDF |
| GET | `/api/calculos/{id}/reportes/empresarial/` | 200, PDF |

Respuesta correcta:

```
HTTP 200
Content-Type: application/pdf
Content-Disposition: attachment; filename="reporte-ejecutivo-calculo-12.pdf"
```

- Con `?ver=1` se usa `inline` en lugar de `attachment`, para abrirlo en el navegador.
- Nombres de archivo: `reporte-ejecutivo-calculo-{id}.pdf` y `reporte-empresarial-calculo-{id}.pdf`.

Errores (JSON, mismo formato del Sprint 2):

| HTTP | codigo | Cuándo |
|---|---|---|
| 401 | — (`detail` de DRF) | Sin autenticación o token inválido |
| 403 | `PERMISO_DENEGADO` | El rol no puede descargar ese reporte (analista y ejecutivo) |
| 404 | — (`detail` de DRF, igual que el Sprint 2) | El cálculo no existe o es de una empresa no permitida |

```json
{
  "exito": false,
  "codigo": "PERMISO_DENEGADO",
  "mensaje": "El reporte ejecutivo solo está disponible para gerentes y administradores."
}
```

## 6. Implementación prevista

| Tarea | Archivo | Contenido |
|---|---|---|
| S3-02, S3-03 | `presupuestos/services/reportes.py` | `datos_reporte_ejecutivo(calculo)` → dict · `generar_reporte_ejecutivo(calculo, usuario)` → bytes del PDF · `generar_reporte_empresarial(calculo, usuario)` → bytes del PDF |
| S3-04 | `api/reportes_views.py` y `api/urls.py` | Las 2 vistas: autenticación, rol, `empresas_permitidas(usuario)` y respuesta PDF |
| Pruebas | `presupuestos/test_reportes.py` y `api/test_reportes_api.py` | Datos del caso Calzados Andinos, que el PDF empiece con `%PDF`, permisos 401, 403 y 404, nombre del archivo |

Frontend (Axel, S3-07): mostrar “Reporte ejecutivo” solo a gerente y administrador, y
“Reporte empresarial” a los tres roles; descargar con el token o la sesión, como las demás APIs.

## 7. Decisiones confirmadas (Brayan, 01/01/2027)

1. El administrador también descarga el reporte ejecutivo (supervisión y pruebas). El analista no.
2. Los PDF se generan solo desde cálculos guardados, sin recalcular ni modificar resultados.
3. Por ahora se usa el nombre “SalesBudget”; el logotipo se agregará después.
4. Los cálculos desactualizados muestran una advertencia visible en rojo al inicio del reporte.
5. Los porcentajes con base cero no se dividen: se muestran como “No aplica”
   (por ejemplo, el crecimiento cuando el último período histórico tiene 0 unidades).

## 8. Cómo quedó implementado

| Archivo | Qué hace |
|---|---|
| `presupuestos/services/reportes.py` | Arma los datos desde el cálculo guardado, permisos del ejecutivo, porcentajes seguros y nombres de archivo |
| `presupuestos/services/reportes_pdf.py` | Dibuja los dos PDF con ReportLab (sin Django); letra Bitstream Vera incrustada |
| `api/reportes_views.py`, `api/urls.py` | Los 2 endpoints, documentados en Swagger y ReDoc |
| `presupuestos/test_reportes.py` | 9 pruebas: datos del caso, PDF válido, desactualizado, base cero, sin modificar datos, roles |
| `api/test_reportes_api.py` | 8 pruebas: descarga por rol, 403, 404, 401, `?ver=1` y nombre del archivo |
| `requirements.txt` | `reportlab==5.0.1` |
