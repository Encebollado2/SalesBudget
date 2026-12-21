# SalesBudget — Servicio de distribución de unidades y ventas brutas
Axel Morales | HU-06 / HU-12 | Avance de lógica independiente.

## Alcance
- Recibe los porcentajes manuales y precios de todas las líneas, ordenados.
- Valida nombre obligatorio, porcentaje 0–100, precio positivo, máximo 2
  decimales y suma exacta de 100.00%.
- Usa Decimal en participaciones, valores originales e importes. Para evitar
  errores binarios, pasar Decimal, cadenas decimales o enteros, no float.
- Redondea las primeras N-1 líneas con ROUND_HALF_UP y asigna a la última el
  remanente. Rechaza un remanente negativo, sin publicar resultados parciales.
- Calcula unidades y ventas brutas por período, por línea y total.
- No modifica la proyección original ni los datos recibidos.
- Consume la respuesta Python de motor.services.calculo.ejecutar_calculo_con_periodos.

No incluye modelos de líneas, formulario, migraciones, persistencia histórica,
API ni pantalla de resultados. Esos pendientes requieren el acuerdo sobre
Escenario y el esquema de snapshots. Tampoco calcula descuentos ni ventas
netas ni formas de pago en este avance. La precisión y límites provienen del
diccionario TI-01.2 propuesto; la última línea se determina por el orden recibido.

## Uso una vez integrado el motor

```python
from motor.services.calculo import ejecutar_calculo_con_periodos
from empresas.services.distribucion import distribuir_proyecciones

historicos = [
    {"periodo_inicio": "2026-01-01", "unidades": 850},
    {"periodo_inicio": "2026-02-01", "unidades": 920},
    {"periodo_inicio": "2026-03-01", "unidades": 980},
    {"periodo_inicio": "2026-04-01", "unidades": 1080},
    {"periodo_inicio": "2026-05-01", "unidades": 1170},
]
lineas = [
    {"nombre": "Damas", "participacion": "45.00", "precio": "38.00"},
    {"nombre": "Caballeros", "participacion": "35.00", "precio": "45.00"},
    {"nombre": "Niños", "participacion": "20.00", "precio": "28.00"},
]
respuesta = ejecutar_calculo_con_periodos(historicos, "mensual", 3)
resultado = distribuir_proyecciones(respuesta, lineas)
print(resultado["total_unidades"])   # 3960
print(resultado["ventas_brutas"])    # Decimal("152262.00")
```

Para una futura API, serializar los Decimal como cadenas decimales exactas.
La validación de fechas consecutivas, mínimos históricos y cálculo de mínimos
cuadrados sigue siendo responsabilidad del motor. El servicio verifica el
contrato de proyecciones y el total antes de devolver un resultado.

## Reglas para integrar con Django
- Las líneas pertenecen al escenario; la suma del 100% se exige al calcular,
  no al registrar cada línea individualmente.
- Mantener orden de líneas explícito en la base y consultar por orden.
- En una única transacción guardar el cálculo, sus líneas snapshot y períodos
  distribuidos; los resultados anteriores no deben cambiar si se editan
  porcentajes o precios. Validar permisos y pertenencia al escenario.
- No modificar ni sustituir la migración empresas/0001_initial.py existente.
- Confirmar con Marianela el modelo Escenario antes de crear las FKs y migraciones.
- No añadir el nuevo avance al PR #2 de empresas, actualmente en revisión.

## Pruebas
Desde la carpeta raíz del proyecto (Windows PowerShell):
```powershell
.\.venv\Scripts\python.exe -m unittest empresas.test_distribucion -v
```
20 pruebas independientes, sin acceso a Django ni PostgreSQL.

Tras integrar el motor:
```powershell
.\.venv\Scripts\python.exe -m unittest empresas.test_distribucion empresas.test_integracion_distribucion -v
```
Las dos pruebas de integración se omiten expresamente si el módulo de motor
aún no está presente. No deben contarse como ejecutadas en ese caso.

En una copia temporal del ZIP de feature/motor se verificaron las 22 pruebas
(20 independientes y 2 con la función original del motor). No se han ejecutado
aún en la máquina de Axel ni se ha realizado merge en GitHub.
