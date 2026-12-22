> Documento histórico de la fase temporal. La implementación vigente está en [frontend-integracion-sprint2.md](frontend-integracion-sprint2.md).

# Frontend Sprint 2: proyecciones y resultados (vista previa)

Sobre la rama feature/frontend, commit 743c285. Mantiene los borradores
de ventas históricas y líneas de producto. No modifica modelos, migraciones,
servicios de cálculo ni API REST de los compañeros.

## Flujo web
- Las cuatro pestañas comparten el escenario y las entradas en memoria.
- Participación manual: porcentajes explícitos que sumen 100,00%.
- Participación automática: todas las líneas necesitan unidades enteras no
  negativas y la suma debe ser positiva. La UI aplica redondeo aritmético
  a dos decimales y ajusta el residuo en la mayor participación por unidades
  vendidas (última entre las empatadas), como el servicio de Marianela
  `participaciones_desde_unidades`. No se mezclan los dos modos. Cambiar
  entre ellos conserva valores de cada modo en memoria, pero solo se usa
  el activo. Los porcentajes no se almacenan.
- Proyecciones: ejecuta el motor existente de mínimos cuadrados, presenta
  a, b, R² (no definido con datos constantes), sumatorias, tabla de cálculo,
  gráfico de históricos/proyectados y los períodos futuros.
- Resultados: usa el servicio de distribución existente, presenta unidades,
  ventas brutas, totales por período y línea y distribución detallada.
  Si el motor/reparto rechaza los datos, no muestra resultados parciales.
- Cambiar cualquier entrada invalida/oculta los resultados y cancela una
  petición pendiente. Recargar o cambiar escenario descarta el borrador.

## Transporte temporal
POST `/preparar-presupuesto/vista-previa/` es una vista web, no una API
de persistencia. Requiere sesión, CSRF, permisos de ver/cambiar escenario.
Si existe `empresas.roles.empresas_permitidas`, se filtra el escenario
mediante esa función tanto al cargar como al calcular. En la base 743c285
aún no existe: se mantienen permisos globales de la versión anterior.
No es un control de acceso completo de todos los módulos del sistema.

El servidor toma la configuración del escenario real, rechaza cambios de
tipo/horizonte desde que se cargó, verifica entradas y llama a
`ejecutar_calculo_con_periodos` y `distribuir_proyecciones`.
Devuelve datos `detalle` y `resumen` alineados con los nombres de los
contratos cuando es posible (sin identificadores, vigencia ni revisión
inventados). Para evitar pérdida de precisión, el transporte temporal usa
texto para cantidades enteras y decimales. Se envían las participaciones
normalizadas (manuales o calculadas localmente) en este transporte;
el servidor comprueba que sean válidas y sumen 100%. Límites de la
vista previa: 500 históricos, 100 líneas, 200 KB de petición, ventas
brutas por fila compatibles con NUMERIC(14,2).

## Pendiente de integración
Cuando los PR de backend y API estén en develop, integrar sus migraciones,
reglas por roles/empresa, períodos semanales, endpoints GET/PUT históricos
y líneas, POST/GET cálculos, detalle y resumen. En PUT de líneas automáticas
enviar `unidades_vendidas` (sin `participacion`); el backend es quien
determina los porcentajes persistidos. Gestionar revision_entradas,
errores 409, lectura de resultados anteriores y vigencia. Adaptar todas las
listas/dashboard y pruebas de permisos/asignaciones al backend integrado.
Revisar si se elimina la vista temporal al sustituirla por el flujo real.
No se afirma que estas operaciones de persistencia estén disponibles.

## Ejemplo verificable
Escenario mensual, horizonte 3; históricos enero-mayo 2027:
840, 920, 1000, 1080, 1160 unidades.
Damas 60%, precio 25,50; Caballeros 40%, precio 20,00.
Proyecciones: 1240, 1320, 1400, total 3960.
a=760, b=80, R²=1, ventas brutas USD 92.268,00.
En modo automático, 600 y 400 unidades dan las mismas participaciones.
Tres líneas con una unidad cada una dan 33,33%, 33,33%, 33,34%.

## Pruebas
139 pruebas Django en SQLite aislado; 15 nuevas de vistas, CSRF, permisos,
errores, precisión, resultado y ausencia de escritura. Prueba interactiva
Chromium de manual/automático, redondeo, resultado, invalidación, rechazo
de proyección negativa y diseño móvil de 393 px. Repetir en PostgreSQL
antes de publicar.
