package com.salesbudget.mobile.main

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.math.BigDecimal

class AnalisisProyeccionTest {

    private fun periodo(fecha: String, ventas: String) =
        AnalisisProyeccion.Periodo(fecha, BigDecimal(ventas))

    private fun linea(nombre: String, ventas: String) =
        AnalisisProyeccion.Linea(nombre, BigDecimal(ventas))

    @Test
    fun calculaVariacionYPromedioConPeriodosOrdenados() {
        val r = AnalisisProyeccion.calcular(
            listOf(
                periodo("2027-08-01", "53830"),
                periodo("2027-06-01", "47678"),
                periodo("2027-07-01", "50754")
            ),
            listOf(linea("A", "60"), linea("B", "40"))
        )
        assertEquals(AnalisisProyeccion.Tendencia.CRECIMIENTO, r.tendencia)
        assertEquals(BigDecimal("6152"), r.diferencia)
        assertEquals(BigDecimal("12.90"), r.variacion)
        assertEquals(BigDecimal("50754.00"), r.promedio)
        assertEquals("2027-08-01", r.maximos.single().fecha)
        assertEquals("2027-06-01", r.minimos.single().fecha)
        assertEquals(BigDecimal("60.00"), r.cuotaLider)
        assertEquals(true, r.concentracionMayoritaria)
    }

    @Test
    fun reconoceDescenso() {
        val r = AnalisisProyeccion.calcular(
            listOf(periodo("2027-06-01", "100"), periodo("2027-07-01", "75")),
            emptyList()
        )
        assertEquals(AnalisisProyeccion.Tendencia.DESCENSO, r.tendencia)
        assertEquals(BigDecimal("-25.00"), r.variacion)
    }

    @Test
    fun reconoceEmpatesSinInventarUnGanador() {
        val r = AnalisisProyeccion.calcular(
            listOf(periodo("2027-06-01", "100"), periodo("2027-07-01", "100.00")),
            listOf(linea("A", "50"), linea("B", "50.00"))
        )
        assertEquals(AnalisisProyeccion.Tendencia.SIN_CAMBIO, r.tendencia)
        assertEquals(2, r.maximos.size)
        assertEquals(2, r.minimos.size)
        assertEquals(2, r.lideres.size)
        assertEquals(BigDecimal("50.00"), r.cuotaLider)
        assertEquals(false, r.concentracionMayoritaria)
    }

    @Test
    fun baseCeroNoDividePorCero() {
        val r = AnalisisProyeccion.calcular(
            listOf(periodo("2027-06-01", "0"), periodo("2027-07-01", "100")),
            emptyList()
        )
        assertEquals(AnalisisProyeccion.Tendencia.CRECIMIENTO, r.tendencia)
        assertEquals(BigDecimal("100"), r.diferencia)
        assertNull(r.variacion)
    }

    @Test
    fun unSoloPeriodoSinVariacion() {
        val r = AnalisisProyeccion.calcular(
            listOf(periodo("2027-06-01", "300")),
            emptyList()
        )
        assertEquals(AnalisisProyeccion.Tendencia.NO_DISPONIBLE, r.tendencia)
        assertEquals(BigDecimal("300.00"), r.promedio)
        assertNull(r.variacion)
    }

    @Test
    fun noAnalizaMontosNegativos() {
        val r = AnalisisProyeccion.calcular(
            listOf(periodo("2027-06-01", "-1"), periodo("2027-07-01", "100")),
            listOf(linea("A", "-5"), linea("B", "100"))
        )
        assertFalse(r.periodosValidos)
        assertFalse(r.lineasValidas)
        assertNull(r.variacion)
        assertNull(r.cuotaLider)
    }

    @Test
    fun rechazaPeriodosDuplicados() {
        val r = AnalisisProyeccion.calcular(
            listOf(periodo("2027-06-01", "10"), periodo("2027-06-01", "20")),
            emptyList()
        )
        assertFalse(r.periodosValidos)
        assertNull(r.promedio)
    }

    @Test
    fun distribucionVaciaOCeroNoProducePorcentajes() {
        val r = AnalisisProyeccion.calcular(emptyList(), listOf(linea("A", "0")))
        assertFalse(r.periodosValidos)
        assertFalse(r.lineasValidas)
        assertNull(r.cuotaLider)
    }

    @Test
    fun concentracionUsaLaCuotaSinRedondear() {
        val r = AnalisisProyeccion.calcular(
            emptyList(), listOf(linea("A", "50001"), linea("B", "50000"))
        )
        assertTrue(r.lineasValidas)
        assertEquals(BigDecimal("50.00"), r.cuotaLider)
        assertEquals(true, r.concentracionMayoritaria)
    }
}
