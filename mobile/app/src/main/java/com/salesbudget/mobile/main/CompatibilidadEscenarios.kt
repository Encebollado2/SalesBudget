package com.salesbudget.mobile.main

/** Compara las condiciones de dos cálculos, no sus resultados económicos. */
internal object CompatibilidadEscenarios {
    data class Condiciones(
        val tipoPeriodo: String,
        val moneda: String,
        val unidad: String,
        val fechas: List<String>
    )

    data class Resultado(
        val tipoPeriodo: Boolean,
        val moneda: Boolean,
        val unidad: Boolean,
        val horizonte: Boolean,
        val fechas: Boolean
    ) {
        val comparable: Boolean
            get() = tipoPeriodo && moneda && unidad && horizonte && fechas
    }

    fun evaluar(a: Condiciones, b: Condiciones): Resultado {
        fun fechasValidas(fechas: List<String>) =
            fechas.isNotEmpty() && fechas.none { it.isBlank() } &&
                fechas.distinct().size == fechas.size

        return Resultado(
            tipoPeriodo = a.tipoPeriodo.isNotBlank() && a.tipoPeriodo == b.tipoPeriodo,
            moneda = a.moneda.isNotBlank() && a.moneda == b.moneda,
            unidad = a.unidad.isNotBlank() && a.unidad == b.unidad,
            horizonte = a.fechas.isNotEmpty() && a.fechas.size == b.fechas.size,
            fechas = fechasValidas(a.fechas) && fechasValidas(b.fechas) &&
                a.fechas.sorted() == b.fechas.sorted()
        )
    }
}
