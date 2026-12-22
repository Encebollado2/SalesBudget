# SalesBudget – Modelos del backend (Sprint 2, parte 1)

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

## Servicios para el cálculo (`presupuestos/services/entradas.py`)

- `validar_historicos(escenario)`: mínimo 5 períodos, sin duplicados y consecutivos (usa `motor.services.periodos.validar_periodos`).
- `validar_participaciones(escenario)`: suma exactamente 100,00 %.
- `calcular_participaciones(escenario)`: calcula el % desde `unidades_vendidas`, con 2 decimales y el remanente en la última línea.
- `validar_escenario_para_calculo(escenario)`: junta las dos validaciones. Devuelve una lista de errores (vacía = se puede calcular).

## Siguiente parte

`Calculo`, `PeriodoProyectado`, `LineaCalculo` y `Distribucion` (persistencia de resultados), usando `motor/services/calculo.py` y `empresas/services/distribucion.py`.
