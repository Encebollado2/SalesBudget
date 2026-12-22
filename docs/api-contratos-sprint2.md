# Contratos API REST - SalesBudget

## Información general

Sprint: 2
Responsable API REST: Brayan Guncay
Responsable backend: Marianela
Responsable frontend: Axel Morales
Estado: Propuesta para revisión e integración

URL base: http://127.0.0.1:8000/api/

## 1. Autenticación

Los endpoints privados requieren el encabezado:

Authorization: Token TOKEN_DE_EJEMPLO

Content-Type: application/json

La documentación de autenticación se encuentra en
api-autenticacion.md.

## 2. Consultar empresas

GET /api/empresas/

Respuesta HTTP 200:

```json
{
    "exito": true,
    "datos": [
        {
            "id": 1,
            "nombre": "Calzados Andinos",
            "unidad_medida": "Pares",
            "moneda": "USD"
        }
    ]
}
```

GET /api/empresas/{id}/ devuelve los datos
de una empresa autorizada.

Solo se muestran las empresas asignadas al usuario.

## 3. Gestionar escenarios

GET /api/empresas/{id}/escenarios/
POST /api/empresas/{id}/escenarios/
GET /api/escenarios/{id}/
PATCH /api/escenarios/{id}/

Ejemplo de representación:

```json
{
    "id": 1,
    "empresa_id": 1,
    "nombre": "Presupuesto de ventas 2027",
    "tipo_periodo": "mensual",
    "horizonte": 3,
    "revision_entradas": 2
}
```

Para crear un escenario se envían nombre,
tipo_periodo y horizonte.

Tipos de período:

- semanal
- mensual
- trimestral
- anual

Horizonte permitido: 1 a 12 períodos.

## 4. Ventas históricas

GET /api/escenarios/{id}/historicos/
PUT /api/escenarios/{id}/historicos/

Ejemplo de solicitud PUT:

```json
{
    "revision_entradas": 2,
    "historicos": [
        {
            "periodo_inicio": "2026-08-01",
            "unidades": 840
        },
        {
            "periodo_inicio": "2026-09-01",
            "unidades": 920
        },
        {
            "periodo_inicio": "2026-10-01",
            "unidades": 1000
        },
        {
            "periodo_inicio": "2026-11-01",
            "unidades": 1080
        },
        {
            "periodo_inicio": "2026-12-01",
            "unidades": 1160
        }
    ]
}
```

Validaciones:

- Unidades enteras no negativas.
- Fechas válidas según el tipo de período.
- Sin períodos duplicados.
- Mínimo cinco períodos consecutivos para calcular.
- PUT reemplaza el conjunto de registros.
- Guardado completo mediante una transacción.

La respuesta incluye los datos guardados
y la nueva revision_entradas.

## 5. Líneas de productos

GET /api/escenarios/{id}/lineas/
PUT /api/escenarios/{id}/lineas/

Ejemplo de solicitud PUT:

```json
{
    "revision_entradas": 3,
    "lineas": [
        {
            "nombre": "Damas",
            "orden": 1,
            "participacion": "60.00",
            "precio": "25.50"
        },
        {
            "nombre": "Caballeros",
            "orden": 2,
            "participacion": "40.00",
            "precio": "20.00"
        }
    ]
}
```

Validaciones:

- Nombre obligatorio.
- Participación entre 0 y 100.
- Precio superior a cero.
- Orden único dentro del escenario.
- La suma de participaciones debe ser
  exactamente 100.00 % antes de calcular.
- Los valores monetarios y porcentajes se
  intercambian como cadenas decimales.

Se debe acordar con backend el mecanismo
para calcular participaciones a partir de
unidades vendidas, cuando corresponda.

## 6. Generar cálculo

POST /api/escenarios/{id}/calculos/

Solicitud:

```json
{
    "revision_entradas": 4
}
```

El servidor obtiene los históricos, las líneas,
el tipo de período y el horizonte guardados.

Reutiliza el motor matemático de mínimos cuadrados,
distribuye las unidades entre las líneas,
calcula ventas brutas y almacena los resultados.

Respuesta propuesta HTTP 201:

```json
{
    "exito": true,
    "codigo": "CALCULO_EXITOSO",
    "datos": {
        "id": 1,
        "escenario_id": 1,
        "revision_entradas": 4,
        "metodo": "minimos_cuadrados",
        "version_motor": "1.0",
        "vigente": true
    }
}
```

## 7. Consultar cálculos

GET /api/escenarios/{id}/calculos/
GET /api/calculos/{id}/

El detalle incluye:

- Identificador del cálculo.
- Fecha de creación.
- Escenario asociado.
- Revisión de las entradas.
- Estado de vigencia.
- Datos históricos utilizados.
- Sumatorias del motor matemático.
- Coeficientes a, b y r2.
- Tabla histórica de mínimos cuadrados.
- Períodos proyectados.
- Copia de las líneas, precios y porcentajes.
- Distribución de unidades y ventas brutas.

Cada cálculo conserva sus datos originales.

Si se modifican las entradas del escenario,
los cálculos anteriores quedan desactualizados,
pero no se sobrescriben.

## 8. Resumen del presupuesto

GET /api/calculos/{id}/resumen/

Respuesta HTTP 200:

```json
{
    "exito": true,
    "datos": {
        "calculo_id": 1,
        "moneda": "USD",
        "unidad_medida": "Pares",
        "total_unidades": 3960,
        "total_ventas_brutas": "92268.00",
        "periodos": [
            {
                "periodo_inicio": "2027-01-01",
                "unidades": 1240,
                "ventas_brutas": "28892.00"
            },
            {
                "periodo_inicio": "2027-02-01",
                "unidades": 1320,
                "ventas_brutas": "30756.00"
            },
            {
                "periodo_inicio": "2027-03-01",
                "unidades": 1400,
                "ventas_brutas": "32620.00"
            }
        ],
        "lineas": [
            {
                "nombre": "Damas",
                "unidades": 2376,
                "ventas_brutas": "60588.00"
            },
            {
                "nombre": "Caballeros",
                "unidades": 1584,
                "ventas_brutas": "31680.00"
            }
        ]
    }
}
```

## 9. Manejo de errores

Ejemplo de validación de negocio:

```json
{
    "exito": false,
    "codigo": "DATOS_INVALIDOS",
    "mensaje": "Revise los datos enviados.",
    "errores": {
        "historicos": [
            "Se requieren al menos cinco períodos."
        ]
    }
}
```

Códigos HTTP:

- 200: consulta o actualización exitosa.
- 201: recurso creado.
- 400: datos inválidos.
- 401: autenticación requerida o token inválido.
- 403: operación no permitida por el rol.
- 404: recurso inexistente o fuera de las empresas autorizadas.
- 409: revisión de entradas desactualizada.
- 429: límite de solicitudes superado.

Los errores de autenticación pueden utilizar
el formato detail de Django REST Framework.

## 10. Permisos propuestos

Administrador:
- Administración y gestión de recursos autorizados.

Analista:
- Consulta, edición de entradas y generación
  de presupuestos de sus empresas asignadas.

Gerente:
- Consulta de presupuestos y resultados
  de sus empresas asignadas.

La matriz definitiva de permisos debe aprobarse
antes de implementar los endpoints.

## 11. Integración

Backend: Marianela.
Frontend web y móvil: Axel Morales.
API REST e integración: Brayan Guncay.

Los contratos son independientes de los nombres
internos de las tablas PostgreSQL.

Los cambios en los contratos deben comunicarse
a todo el equipo antes de su implementación.