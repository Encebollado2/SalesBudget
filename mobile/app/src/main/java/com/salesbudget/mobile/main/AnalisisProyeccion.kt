package com.salesbudget.mobile.main

import java.math.BigDecimal
import java.math.RoundingMode

/**
 * Indicadores descriptivos sobre proyecciones guardadas.
 * No predice ventas nuevas ni mide la precisión estadística del modelo.
 */
object AnalisisProyeccion {

    data class Periodo(val fecha: String, val ventas: BigDecimal)
    data class Linea(val nombre: String, val ventas: BigDecimal)

    enum class Tendencia {
        CRECIMIENTO, DESCENSO, SIN_CAMBIO, NO_DISPONIBLE
    }

    data class Resultado(
        val tendencia: Tendencia,
        val primero: Periodo?,
        val ultimo: Periodo?,
        val diferencia: BigDecimal?,
        val variacion: BigDecimal?,
        val promedio: BigDecimal?,
        val maximos: List<Periodo>,
        val minimos: List<Periodo>,
        val lideres: List<Linea>,
        val cuotaLider: BigDecimal?,
        val concentracionMayoritaria: Boolean?,
        val periodosValidos: Boolean,
        val lineasValidas: Boolean
    )

    fun calcular(periodos: List<Periodo>, lineas: List<Linea>): Resultado {
        val ordenados = periodos.sortedBy { it.fecha }

        // La API usa fechas ISO de inicio de período. No se compara una
        // secuencia si faltan valores, existen duplicados o montos negativos.
        val periodosValidos = ordenados.isNotEmpty() &&
            ordenados.all { it.fecha.isNotBlank() && it.ventas.signum() >= 0 } &&
            ordenados.map { it.fecha }.distinct().size == ordenados.size

        val primero = if (periodosValidos) ordenados.first() else null
        val ultimo = if (periodosValidos) ordenados.last() else null

        val diferencia = if (primero != null && ultimo != null && ordenados.size >= 2) {
            ultimo.ventas.subtract(primero.ventas)
        } else null

        val tendencia = when (diferencia?.signum()) {
            1 -> Tendencia.CRECIMIENTO
            -1 -> Tendencia.DESCENSO
            0 -> Tendencia.SIN_CAMBIO
            else -> Tendencia.NO_DISPONIBLE
        }

        val variacion = if (diferencia != null && primero != null && primero.ventas.signum() > 0) {
            diferencia.multiply(BigDecimal(100))
                .divide(primero.ventas, 2, RoundingMode.HALF_UP)
        } else null

        val promedio = if (periodosValidos) {
            ordenados.fold(BigDecimal.ZERO) { suma, p -> suma.add(p.ventas) }
                .divide(BigDecimal(ordenados.size), 2, RoundingMode.HALF_UP)
        } else null

        val maximo = if (periodosValidos) ordenados.maxOf { it.ventas } else null
        val minimo = if (periodosValidos) ordenados.minOf { it.ventas } else null
        val maximos = if (maximo != null) ordenados.filter { it.ventas.compareTo(maximo) == 0 }
            else emptyList()
        val minimos = if (minimo != null) ordenados.filter { it.ventas.compareTo(minimo) == 0 }
            else emptyList()

        val totalLineas = lineas.fold(BigDecimal.ZERO) { suma, linea -> suma.add(linea.ventas) }
        val lineasValidas = lineas.isNotEmpty() &&
            lineas.all { it.nombre.isNotBlank() && it.ventas.signum() >= 0 } &&
            totalLineas.signum() > 0

        val maximoLinea = if (lineasValidas) lineas.maxOf { it.ventas } else null
        val lideres = if (maximoLinea != null) {
            lineas.filter { it.ventas.compareTo(maximoLinea) == 0 }
        } else emptyList()
        val cuota = maximoLinea?.multiply(BigDecimal(100))
            ?.divide(totalLineas, 2, RoundingMode.HALF_UP)

        // La regla es estrictamente >50%, sin usar porcentajes redondeados.
        val concentracion = maximoLinea?.multiply(BigDecimal(2))
            ?.let { it.compareTo(totalLineas) > 0 }

        return Resultado(
            tendencia, primero, ultimo, diferencia, variacion, promedio,
            maximos, minimos, lideres, cuota, concentracion,
            periodosValidos, lineasValidas
        )
    }
}
