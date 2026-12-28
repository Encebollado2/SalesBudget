package com.salesbudget.mobile.main

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CompatibilidadEscenariosTest {
    private val base = CompatibilidadEscenarios.Condiciones(
        "mensual", "USD", "Pares", listOf("2027-06-01", "2027-07-01", "2027-08-01")
    )

    @Test fun mismosPeriodosEnOtroOrdenSonComparables() {
        assertTrue(CompatibilidadEscenarios.evaluar(base, base.copy(
            fechas = base.fechas.reversed()
        )).comparable)
    }

    @Test fun mismoHorizonteConOtrasFechasNoEsComparable() {
        val resultado = CompatibilidadEscenarios.evaluar(base, base.copy(
            fechas = listOf("2027-09-01", "2027-10-01", "2027-11-01")
        ))
        assertTrue(resultado.horizonte)
        assertFalse(resultado.fechas)
        assertFalse(resultado.comparable)
    }

    @Test fun mismosExtremosConFechaIntermediaDiferenteNoSonComparables() {
        assertFalse(CompatibilidadEscenarios.evaluar(base, base.copy(
            fechas = listOf("2027-06-01", "2027-07-15", "2027-08-01")
        )).comparable)
    }

    @Test fun monedaDistintaNoEsComparable() {
        assertFalse(CompatibilidadEscenarios.evaluar(base, base.copy(moneda = "EUR")).comparable)
    }

    @Test fun unidadDistintaNoEsComparable() {
        assertFalse(CompatibilidadEscenarios.evaluar(base, base.copy(unidad = "Cajas")).comparable)
    }

    @Test fun tipoDePeriodoDistintoNoEsComparable() {
        assertFalse(CompatibilidadEscenarios.evaluar(base, base.copy(tipoPeriodo = "trimestral")).comparable)
    }

    @Test fun horizonteDistintoNoEsComparable() {
        assertFalse(CompatibilidadEscenarios.evaluar(base, base.copy(fechas = base.fechas.take(2))).comparable)
    }

    @Test fun periodosDuplicadosNoSonComparables() {
        val repetido = base.copy(fechas = listOf("2027-06-01", "2027-06-01"))
        assertFalse(CompatibilidadEscenarios.evaluar(repetido, repetido).comparable)
    }

    @Test fun periodosVaciosNoSonComparables() {
        val vacio = base.copy(fechas = emptyList())
        assertFalse(CompatibilidadEscenarios.evaluar(vacio, vacio).comparable)
    }

    @Test fun fechasEnBlancoNoSonComparables() {
        val invalido = base.copy(fechas = listOf(""))
        assertFalse(CompatibilidadEscenarios.evaluar(invalido, invalido).comparable)
    }
}
