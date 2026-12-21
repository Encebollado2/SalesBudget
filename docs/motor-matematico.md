
# SalesBudget - Motor matemático

## 1. Información general

- Proyecto: SalesBudget
- Responsable: Brayan Guncay Guerrero
- Sprint: 1
- Rama: feature/motor
- Versión: 1.0
- Método: Mínimos cuadrados
- Lenguaje: Python 3.12
- Framework: Django 5.2 y Django REST Framework

## 2. Objetivo

Proyectar las ventas futuras a partir de datos históricos
mediante regresión lineal por mínimos cuadrados.

El motor es independiente de la base de datos y puede
ser utilizado desde otros módulos de SalesBudget.

## 3. Estructura del módulo

motor/
    services/
        __init__.py
        validaciones.py
        minimos_cuadrados.py
        proyecciones.py
        periodos.py
        calculo.py
    serializers.py
    views.py
    urls.py
    tests.py

## 4. Modelo matemático

Ecuación de regresión lineal:

Y = a + bX

Donde:

- X: número del período.
- Y: unidades proyectadas.
- a: intercepto.
- b: pendiente.
- R²: coeficiente de determinación.

El motor utiliza Decimal para los cálculos y
ROUND_HALF_UP para redondear las unidades proyectadas.

## 5. Reglas de negocio

- Mínimo de 5 períodos históricos.
- Horizonte entre 1 y 12 períodos.
- Unidades históricas enteras y no negativas.
- No se permiten períodos duplicados.
- Los períodos deben ser consecutivos.
- Los históricos se ordenan cronológicamente.
- No se permiten proyecciones negativas.
- Se permiten proyecciones iguales a cero.
- R² es nulo cuando las ventas son constantes.

Tipos de períodos admitidos:

- semanal
- mensual
- trimestral
- anual

Las semanas comienzan los lunes.
Los demás períodos comienzan según el calendario
convencional. Estas convenciones están pendientes
de confirmación con el equipo.

## 6. Integración directa con Python

    from motor.services.calculo import (
        ejecutar_calculo_con_periodos
    )

    historicos = [
        {"periodo_inicio": "2026-01-01", "unidades": 850},
        {"periodo_inicio": "2026-02-01", "unidades": 920},
        {"periodo_inicio": "2026-03-01", "unidades": 980},
        {"periodo_inicio": "2026-04-01", "unidades": 1080},
        {"periodo_inicio": "2026-05-01", "unidades": 1170}
    ]

    resultado = ejecutar_calculo_con_periodos(
        historicos=historicos,
        tipo_periodo="mensual",
        horizonte=3
    )

    if resultado["exito"]:
        datos = resultado["datos"]
        proyecciones = datos["proyecciones"]
    else:
        print(resultado["mensaje"])

## 7. API REST

Método: POST

Endpoint:

    /api/motor/calcular/

URL local:

    http://127.0.0.1:8000/api/motor/calcular/

Content-Type: application/json

Requiere autenticación.

Para pruebas locales se admite Basic Auth según
la configuración de Django REST Framework.

## 8. Ejemplo de solicitud JSON

    {
        "historicos": [
            {"periodo_inicio": "2026-01-01", "unidades": 850},
            {"periodo_inicio": "2026-02-01", "unidades": 920},
            {"periodo_inicio": "2026-03-01", "unidades": 980},
            {"periodo_inicio": "2026-04-01", "unidades": 1080},
            {"periodo_inicio": "2026-05-01", "unidades": 1170}
        ],
        "tipo_periodo": "mensual",
        "horizonte": 3
    }

## 9. Contrato de respuesta

Campos principales:

- exito: booleano.
- codigo: identificador del resultado.
- mensaje: descripción del resultado.
- metodo: método matemático utilizado.
- version: versión del motor.
- datos: resultados del cálculo o null.

El objeto datos contiene:

- n
- suma_x
- suma_y
- suma_x2
- suma_y2
- suma_xy
- a
- b
- r2
- tabla
- horizonte
- proyecciones
- total_proyectado
- tipo_periodo
- fecha_inicio_historico
- fecha_fin_historico

Los valores Decimal se serializan como cadenas
para conservar la precisión.

Las unidades proyectadas se devuelven como enteros.

## 10. Caso de aceptación

Ventas históricas:

850, 920, 980, 1080, 1170

Resultados:

- a = 760
- b = 80
- R² = 0.9907120743 aproximadamente.
- Ecuación: Y = 760 + 80X

| Periodo | Fecha | Unidades |
|---------|-------|----------|
| 6 | 2026-06-01 | 1240 |
| 7 | 2026-07-01 | 1320 |
| 8 | 2026-08-01 | 1400 |

Total proyectado: 3960 unidades.

## 11. Códigos HTTP

| Codigo | Descripcion |
|--------|-------------|
| 200 | Calculo exitoso |
| 400 | Datos invalidos |
| 401/403 | Acceso no autorizado |
| 405 | Metodo no permitido |

## 12. Pruebas

Ejecutar:

    python manage.py test motor -v 2

La suite contiene 47 pruebas automatizadas, todas aprobadas.
También se realizaron 5 pruebas manuales con Postman,
todas con resultados satisfactorios.

Pruebas manuales realizadas con Postman:

- Calculo exitoso: aprobado.
- Historicos insuficientes: aprobado.
- Periodos no consecutivos: aprobado.
- Horizonte invalido: aprobado.
- Solicitud sin autenticacion: aprobado.

## 13. Alcance y responsabilidades

El motor es responsable de:

- Validar los datos de entrada.
- Calcular la regresion lineal.
- Generar las proyecciones.
- Generar las fechas futuras.
- Entregar resultados estructurados.

La integracion con otros modulos se encargara de:

- Consultar los historicos de PostgreSQL.
- Almacenar los resultados.
- Administrar empresas y escenarios.
- Controlar las revisiones de los calculos.
- Distribuir unidades por lineas de productos.
- Generar presupuestos monetarios.

La persistencia y distribucion de productos
todavia no forman parte del motor implementado.

## 14. Seguridad

La API requiere un usuario autenticado.

Basic Auth se utiliza para pruebas locales.
En produccion se requiere HTTPS y definir
el mecanismo definitivo de autenticacion.
