# Contratos API REST - SalesBudget

## Información general

- Sprint: 2
- Responsable API REST: Brayan Guncay
- Responsable backend: Marianela
- Responsable frontend: Axel Morales
- Estado: Implementado y verificado localmente. Pendiente de integración en develop.
- Operaciones REST implementadas: 17
- Pruebas automatizadas de la API: 62 exitosas.
- Pruebas automatizadas del proyecto: 234 exitosas.

URL base: http://127.0.0.1:8000/api/

## 1. Autenticación

| Método | Endpoint |
|---|---|
| POST | /api/auth/login/ |
| GET | /api/auth/me/ |
| POST | /api/auth/logout/ |

Los endpoints privados requieren los encabezados:

Authorization: Token TOKEN_DE_EJEMPLO
Content-Type: application/json

La documentación detallada se encuentra en
api-autenticacion.md.

## 2. Consulta de empresas

| Método | Endpoint |
|---|---|
| GET | /api/empresas/ |
| GET | /api/empresas/{id}/ |

Ejemplo de respuesta HTTP 200:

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

La consulta individual devuelve un objeto en datos.

Los administradores y superusuarios pueden consultar
todas las empresas.

Los analistas y gerentes únicamente pueden consultar
las empresas que tienen asignadas.

## 3. Gestión de escenarios

| Método | Endpoint |
|---|---|
| GET | /api/empresas/{id}/escenarios/ |
| POST | /api/empresas/{id}/escenarios/ |
| GET | /api/escenarios/{id}/ |
| PATCH | /api/escenarios/{id}/ |

Ejemplo de creación:

```json
{
    "nombre": "Presupuesto de ventas 2027",
    "tipo_periodo": "mensual",
    "horizonte": 3
}
```

Representación del escenario en datos:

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

Tipos de período admitidos:

- semanal
- mensual
- trimestral
- anual

Horizonte: de 1 a 12 períodos.
Valor predeterminado: 3 períodos.

PATCH permite actualizar parcialmente el nombre,
tipo de período y horizonte.

Se admite revision_entradas como control de
concurrencia opcional en PATCH.

No se permite trasladar un escenario a otra empresa
mediante PATCH.

## 4. Ventas históricas

| Método | Endpoint |
|---|---|
| GET | /api/escenarios/{id}/historicos/ |
| PUT | /api/escenarios/{id}/historicos/ |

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
- Fechas alineadas con el tipo de período.
- Sin períodos duplicados.
- Al menos 5 períodos consecutivos para calcular.
- Se permite guardar menos de 5 períodos.
- PUT reemplaza todos los registros anteriores.
- La operación se ejecuta en una transacción.
- revision_entradas es obligatoria.

GET devuelve revision_entradas e historicos
dentro de datos.

PUT devuelve HTTP 200, el código
HISTORICOS_ACTUALIZADOS y los datos guardados
con la nueva revisión.

## 5. Líneas de productos

| Método | Endpoint |
|---|---|
| GET | /api/escenarios/{id}/lineas/ |
| PUT | /api/escenarios/{id}/lineas/ |

Existen dos modos de registro.

### 5.1. Modo manual

Se proporcionan directamente las participaciones.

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

### 5.2. Modo automático

Se proporcionan las unidades vendidas históricamente
por cada línea, sin enviar participacion.

```json
{
    "revision_entradas": 3,
    "lineas": [
        {
            "nombre": "Damas",
            "orden": 1,
            "unidades_vendidas": 600,
            "precio": "25.50"
        },
        {
            "nombre": "Caballeros",
            "orden": 2,
            "unidades_vendidas": 400,
            "precio": "20.00"
        }
    ]
}
```

El backend obtiene automáticamente:

- Damas: 60.00 %
- Caballeros: 40.00 %

Las participaciones se redondean a dos decimales.

El ajuste del remanente se aplica a la línea con
mayor cantidad de unidades vendidas, utilizando
la última entre las empatadas.

### 5.3. Validaciones

- Nombre obligatorio y único dentro del escenario.
- Orden único dentro del escenario.
- Participación entre 0 y 100.
- Precio superior a cero.
- No se pueden mezclar los modos de registro.
- En modo automático, el total de unidades
  vendidas debe ser superior a cero.
- Las participaciones deben sumar exactamente
  100.00 % antes de generar el cálculo.
- Precios y porcentajes se intercambian como
  cadenas decimales.
- revision_entradas es obligatoria para PUT.
- PUT reemplaza el conjunto completo de líneas.

La respuesta contiene revision_entradas, modo
y lineas dentro de datos.

El campo modo utiliza los valores manual o automatico
cuando existen líneas registradas.

PUT devuelve HTTP 200 y el código LINEAS_ACTUALIZADAS.

## 6. Generación de cálculos

POST /api/escenarios/{id}/calculos/

Solicitud:

```json
{
    "revision_entradas": 4
}
```

El servidor obtiene los históricos, líneas de
producto, tipo de período y horizonte guardados.

El backend ejecuta el método de mínimos cuadrados,
distribuye las unidades entre las líneas de producto,
calcula las ventas brutas y conserva los resultados.

Respuesta HTTP 201:

- exito: true
- codigo: CALCULO_EXITOSO
- mensaje: Presupuesto calculado correctamente.
- datos: detalle completo del cálculo generado.

Cada ejecución exitosa crea un nuevo cálculo.

La generación de un cálculo no incrementa
revision_entradas ni sobrescribe cálculos anteriores.

## 7. Consulta de cálculos

| Método | Endpoint |
|---|---|
| GET | /api/escenarios/{id}/calculos/ |
| GET | /api/calculos/{id}/ |

La consulta del historial devuelve una lista
de cálculos dentro de datos.

El detalle contiene, entre otros, los campos:

- id
- escenario_id
- fecha
- revision_entradas
- metodo
- version_motor
- vigente
- total_proyectado
- tipo_periodo
- horizonte
- historicos
- sumatorias
- a
- b
- r2
- tabla_historica
- lineas
- periodos

Los períodos incluyen sus resultados proyectados
y la distribución de unidades y ventas brutas.

Los cálculos conservan los valores originales
utilizados al momento de su generación.

Si cambian las entradas del escenario, los cálculos
anteriores quedan desactualizados, con vigente=false.

Los cálculos desactualizados pueden seguir consultándose.

## 8. Resumen del presupuesto

GET /api/calculos/{id}/resumen/

Ejemplo de datos de respuesta HTTP 200:

```json
{
    "exito": true,
    "datos": {
        "calculo_id": 1,
        "vigente": true,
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

Ejemplo de validación:

```json
{
    "exito": false,
    "codigo": "DATOS_INVALIDOS",
    "mensaje": "Revise los datos enviados.",
    "errores": {
        "revision_entradas": [
            "Debe proporcionar una revisión entera no negativa."
        ]
    }
}
```

Códigos HTTP:

- 200: consulta o actualización exitosa.
- 201: recurso creado correctamente.
- 400: datos inválidos.
- 401: autenticación requerida o token inválido.
- 403: operación no permitida por el rol.
- 404: recurso inexistente o fuera de las empresas autorizadas.
- 409: revisión de entradas desactualizada.

Las respuestas HTTP 409 incluyen:

- exito: false
- codigo: REVISION_DESACTUALIZADA
- mensaje
- revision_enviada
- revision_actual

El frontend debe volver a consultar los datos vigentes
antes de intentar guardar nuevamente.

Los errores de autenticación y autorización pueden
utilizar el campo detail de Django REST Framework.

## 10. Matriz de permisos implementada

| Operación | Administrador | Analista | Gerente |
|---|---|---|---|
| Consultar empresas | Sí | Asignadas | Asignadas |
| Consultar escenarios | Sí | Asignados | Asignados |
| Crear escenarios | Sí | Asignados | No |
| Editar escenarios | Sí | Asignados | No |
| Consultar históricos y líneas | Sí | Asignados | Asignados |
| Modificar históricos y líneas | Sí | Asignados | No |
| Generar cálculos | Sí | Asignados | No |
| Consultar cálculos | Sí | Asignados | Asignados |

La administración de usuarios, roles, asignaciones
y creación de empresas no forma parte de estos
endpoints REST del Sprint 2.

## 11. Flujo de integración para frontend

1. Iniciar sesión.
2. Consultar empresas autorizadas.
3. Seleccionar una empresa.
4. Crear o seleccionar un escenario.
5. Consultar y registrar históricos.
6. Consultar y registrar líneas de productos.
7. Obtener la revisión vigente.
8. Generar el cálculo.
9. Consultar los resultados y el resumen.
10. Consultar cálculos anteriores cuando sea necesario.

Después de cada actualización de entradas,
el frontend debe conservar la nueva revision_entradas.

El frontend no debe volver a implementar el motor
matemático ni recalcular las ventas brutas.

La fuente oficial de los resultados es el backend.

## 12. Evidencias de verificación

Pruebas automatizadas:

- Autenticación: 10 pruebas.
- Consulta de empresas y escenarios: 14 pruebas.
- Creación y actualización de escenarios: 10 pruebas.
- Históricos y líneas de producto: 14 pruebas.
- Cálculos e integración: 14 pruebas.

Total API REST: 62 pruebas exitosas.
Total SalesBudget: 234 pruebas exitosas.

No se detectaron cambios pendientes de generar
en las migraciones de Django.

Se verificó la persistencia de resultados,
el aislamiento entre empresas, los permisos por rol
y la conservación de cálculos anteriores.