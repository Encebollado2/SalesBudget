# SalesBudget – Modelos y servicios del backend (Sprint 2)

Responsable: Mayory Taijint · Rama: `feature/backend`

Los nombres físicos siguen la convención de Django `app_modelo`.

## Implementado en esta parte

| Modelo (app) | Tabla PostgreSQL | Campos | Relaciones y reglas |
|---|---|---|---|
| `Empresa` (empresas) | `empresas_empresa` | id, nombre, unidad_medida, moneda | nombre único sin distinguir mayúsculas; moneda USD |
| `UsuarioEmpresa` (empresas) | `empresas_usuarioempresa` | id, usuario_id, empresa_id | FK a `auth_user` y a `Empresa`; UNIQUE(usuario, empresa). `related_name`: `usuario.empresas_asignadas`, `empresa.usuarios_asignados` |
| `Escenario` (presupuestos) | `presupuestos_escenario` | id, empresa_id, nombre, tipo_periodo, horizonte, revision_entradas, creado, actualizado | tipo_periodo: semanal, mensual, trimestral, anual; horizonte 1–12 (def. 3); UNIQUE(empresa, nombre). `revision_entradas` aumenta al cambiar ventas, líneas, horizonte o tipo de período |
| `VentaHistorica` (presupuestos) | `presupuestos_ventahistorica` | id, escenario_id, periodo_inicio (DATE), unidades (BIGINT ≥ 0) | FK a Escenario (`escenario.ventas`); UNIQUE(escenario, periodo_inicio); el inicio del período sigue las reglas del motor |
| `LineaProducto` (presupuestos) | `presupuestos_lineaproducto` | id, escenario_id, nombre, orden, participacion NUMERIC(5,2), unidades_vendidas (opcional), precio NUMERIC(12,2) | FK a Escenario (`escenario.lineas`); UNIQUE(escenario, orden) y (escenario, nombre); participación 0–100; precio > 0 |

## Roles (grupos de Django)

Se crean solos al ejecutar `migrate`: **administrador** (todo en empresas, presupuestos, usuarios y grupos), **analista** (crea y edita empresas, escenarios, ventas y líneas; calcula) y **gerente** (solo consulta). Un usuario tiene un solo rol.

Funciones en `empresas/roles.py`:
- `asignar_rol(usuario, "gerente")`: deja al usuario con un único rol.
- `rol_de(usuario)`: devuelve el nombre del rol.
- `empresas_permitidas(usuario)`: empresas que puede ver (todas para administrador y superusuario). **Usar en vistas y API.**

## Resultados del cálculo (parte 2)

| Modelo | Tabla | Campos | Reglas |
|---|---|---|---|
| `Calculo` | `presupuestos_calculo` | id, escenario_id, fecha, revision_entradas, metodo, version_motor, tipo_periodo, horizonte, n, suma_x, suma_y, suma_x2, suma_y2, suma_xy, a, b, r2, total_proyectado, tabla_historica (JSONB), entradas (JSONB) | `escenario.calculos`; nunca se modifica. Propiedad `vigente` = su revision_entradas es igual a la del escenario |
| `PeriodoProyectado` | `presupuestos_periodoproyectado` | id, calculo_id, x, periodo_inicio, valor_proyectado NUMERIC(34,10), unidades | `calculo.periodos`; UNIQUE(calculo, x) |
| `LineaCalculo` | `presupuestos_lineacalculo` | id, calculo_id, nombre, orden, participacion, precio | copia de las líneas al calcular; `calculo.lineas`; UNIQUE(calculo, orden) |
| `Distribucion` | `presupuestos_distribucion` | id, periodo_proyectado_id, linea_calculo_id, unidades, ventas_brutas NUMERIC(14,2) | UNIQUE(periodo_proyectado, linea_calculo); la suma de unidades por período = unidades proyectadas |

## Servicios para la API

La API solo llama a estas funciones; toda la lógica y las validaciones están aquí.

### Errores (en `presupuestos/services/entradas.py`)

| Excepción | HTTP | Datos |
|---|---|---|
| `ErrorDeDatos` | 400 `DATOS_INVALIDOS` | `.errores` = `{"historicos": [...], "lineas": [...], "calculo": [...], "revision_entradas": [...]}` (solo las claves con errores) |
| `RevisionDesactualizada` | 409 `REVISION_DESACTUALIZADA` | `.enviada`, `.actual`, `str(error)` = mensaje |

### Históricos y líneas (`presupuestos/services/entradas.py`)

| Función | Parámetros | Devuelve |
|---|---|---|
| `historicos_como_dict(escenario)` | escenario | `[{"periodo_inicio": "2027-01-01", "unidades": 850}, ...]` (GET) |
| `reemplazar_historicos(escenario, historicos, revision_entradas)` | lista del PUT, revisión enviada | `{"revision_entradas": 2, "historicos": [...]}` |
| `lineas_como_dict(escenario)` | escenario | `[{"nombre", "orden", "participacion": "45.00", "precio": "38.00", "unidades_vendidas": null}]` (GET) |
| `modo_de_lineas(escenario)` | escenario | `"manual"` o `"automatico"` |
| `reemplazar_lineas(escenario, lineas, revision_entradas)` | lista del PUT, revisión enviada | `{"revision_entradas": 3, "modo": "manual", "lineas": [...]}` |
| `errores_para_calculo(escenario)` | escenario | `{}` si está listo; si no, `{"historicos": [...], "lineas": [...]}` |

Reglas de `reemplazar_*`: guardan todo o nada (una transacción), bloquean el escenario mientras guardan, reemplazan todos los registros anteriores y suben `revision_entradas` una sola vez. Se pueden guardar menos de 5 períodos o porcentajes que no sumen 100; eso se exige al calcular.

Líneas, dos modos sin mezclar:
- **Manual:** todas las líneas traen `participacion` y ninguna `unidades_vendidas`.
- **Automático:** todas traen `unidades_vendidas` (suma > 0) y ninguna `participacion`. Cada % se redondea a 2 decimales (ROUND_HALF_UP) y la diferencia se suma a la línea con más unidades vendidas (en empate, la última). La suma da 100,00 % y ningún % es negativo (`participaciones_desde_unidades`).

### Cálculo (`presupuestos/services/calculos.py`)

| Función | Parámetros | Devuelve |
|---|---|---|
| `generar_calculo(escenario, revision_entradas)` | escenario, revisión enviada | objeto `Calculo` nuevo (respuesta 201) |
| `datos_basicos_calculo(calculo)` | calculo | `{"id", "escenario_id", "fecha", "revision_entradas", "metodo", "version_motor", "vigente", "total_proyectado"}` |
| `calculos_de_escenario(escenario)` | escenario | lista de `datos_basicos_calculo`, del más reciente al más antiguo |
| `detalle_calculo(calculo)` | calculo | datos básicos + tipo_periodo, horizonte, historicos, sumatorias, a, b, r2, tabla_historica, lineas y periodos (cada uno con su `distribucion`) |
| `resumen_calculo(calculo)` | calculo | `{"calculo_id", "vigente", "moneda", "unidad_medida", "total_unidades", "total_ventas_brutas", "periodos": [...], "lineas": [...]}` (formato del contrato) |

`generar_calculo` valida el escenario, ejecuta `ejecutar_calculo_con_periodos`, distribuye con `distribuir_proyecciones` y guarda todo en una transacción. No cambia `revision_entradas` ni borra cálculos anteriores. Decimales y dinero salen como texto (`"152262.00"`).

Ejemplo de uso en una vista:

```python
from presupuestos.services.entradas import ErrorDeDatos, RevisionDesactualizada
from presupuestos.services.calculos import generar_calculo, datos_basicos_calculo

try:
    calculo = generar_calculo(escenario, request.data.get("revision_entradas"))
except RevisionDesactualizada as e:
    return Response({"exito": False, "codigo": e.codigo, "mensaje": str(e)}, status=409)
except ErrorDeDatos as e:
    return Response({"exito": False, "codigo": e.codigo, "mensaje": str(e), "errores": e.errores}, status=400)
return Response({"exito": True, "codigo": "CALCULO_EXITOSO", "datos": datos_basicos_calculo(calculo)}, status=201)
```

La API se encarga de autenticar, revisar el rol y filtrar con `empresas_permitidas(usuario)` (404 si el escenario no es de una empresa permitida).

## Otras funciones de `entradas.py`

- `validar_historicos(escenario)` y `validar_participaciones(escenario)`: listas de errores.
- `validar_escenario_para_calculo(escenario)`: junta las dos (lista vacía = se puede calcular).
- `calcular_participaciones(escenario)`: recalcula y guarda los % de las líneas ya registradas desde sus unidades vendidas.
