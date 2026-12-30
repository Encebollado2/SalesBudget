package com.salesbudget.mobile.main

import android.content.Intent
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.View
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.lifecycle.lifecycleScope
import com.google.android.material.button.MaterialButton
import com.google.gson.JsonParseException
import com.salesbudget.mobile.R
import com.salesbudget.mobile.data.ResumenCalculo
import com.salesbudget.mobile.services.RetrofitInstance
import com.salesbudget.mobile.services.Sesion
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import java.io.IOException
import java.math.BigDecimal
import java.math.RoundingMode
import java.text.DecimalFormat
import java.text.DecimalFormatSymbols
import java.util.Locale

class DetalleProyeccionActivity : AppCompatActivity() {

    companion object {
        const val EXTRA_CALCULO_ID = "calculo_id"
        const val EXTRA_ESCENARIO = "escenario_nombre"
    }

    private data class Punto(val fecha: String, val ventas: BigDecimal)
    private data class Linea(val nombre: String, val ventas: BigDecimal)

    private lateinit var progreso: ProgressBar
    private lateinit var estado: TextView
    private lateinit var contenido: LinearLayout
    private lateinit var reintentar: MaterialButton
    private lateinit var anterior: MaterialButton
    private lateinit var siguiente: MaterialButton
    private lateinit var grafico: GraficoVentasView
    private lateinit var anillo: GraficoParticipacionView

    private val naranja = Color.parseColor("#FFA257")
    private val gris = Color.parseColor("#B4C1CF")
    private val verde = Color.parseColor("#80DFB0")
    private var cargando = false
    private var calculoId = -1
    private var moneda = "USD"
    private var puntos = emptyList<Punto>()
    private var filasPeriodos = emptyList<TextView>()
    private var seleccionado = 0

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Sesion.token.isNullOrBlank() || Sesion.usuario == null) {
            volverLogin()
            return
        }

        WindowCompat.setDecorFitsSystemWindows(window, false)
        setContentView(R.layout.activity_detalle_proyeccion)
        configurarInsets()

        calculoId = intent.getIntExtra(EXTRA_CALCULO_ID, -1)

        progreso = findViewById(R.id.detalleProgreso)
        estado = findViewById(R.id.detalleEstado)
        contenido = findViewById(R.id.detalleContenido)
        reintentar = findViewById(R.id.detalleReintentar)
        anterior = findViewById(R.id.detalleAnterior)
        siguiente = findViewById(R.id.detalleSiguiente)
        grafico = findViewById(R.id.detalleGraficoVentas)
        anillo = findViewById(R.id.detalleGraficoParticipacion)

        findViewById<View>(R.id.detalleVolver).setOnClickListener { finish() }
        findViewById<TextView>(R.id.detalleEscenario).text =
            intent.getStringExtra(EXTRA_ESCENARIO).orEmpty().ifBlank { "Presupuesto guardado" }

        reintentar.setOnClickListener { cargar() }
        anterior.setOnClickListener { seleccionar(seleccionado - 1) }
        siguiente.setOnClickListener { seleccionar(seleccionado + 1) }
        grafico.alSeleccionar = { seleccionar(it) }

        if (calculoId <= 0) {
            mostrarError("No se recibió un cálculo válido.", false)
            return
        }
        ReportesProyeccion.configurar(this, calculoId)
        cargar()
    }

    private fun cargar() {
        if (cargando) return
        val token = Sesion.token
        if (token.isNullOrBlank()) {
            volverLogin()
            return
        }

        cargando = true
        progreso.visibility = View.VISIBLE
        estado.visibility = View.VISIBLE
        estado.text = "Consultando proyección…"
        reintentar.visibility = View.GONE
        contenido.visibility = View.GONE

        lifecycleScope.launch {
            try {
                val api = RetrofitInstance.getRetrofitService(this@DetalleProyeccionActivity)
                val respuesta = api.obtenerResumen("Token $token", calculoId)

                if (respuesta.code() == 401) {
                    volverLogin()
                    return@launch
                }
                if (!respuesta.isSuccessful) {
                    val mensaje = when (respuesta.code()) {
                        403 -> "No tienes permiso para consultar este cálculo."
                        404 -> "El cálculo no está disponible."
                        429 -> "Demasiadas solicitudes. Inténtalo más tarde."
                        else -> "No se pudo consultar el cálculo."
                    }
                    mostrarError(mensaje, respuesta.code() !in listOf(403, 404))
                    return@launch
                }

                val resumen = respuesta.body()?.takeIf { it.exito }?.datos
                if (resumen == null) {
                    mostrarError("El servidor no devolvió el resumen.")
                    return@launch
                }
                mostrarResumen(resumen)
            } catch (e: CancellationException) {
                throw e
            } catch (e: IOException) {
                mostrarError("No se pudo conectar con SalesBudget. Comprueba el servidor.")
            } catch (e: JsonParseException) {
                mostrarError("El servidor devolvió una respuesta no válida.")
            } catch (e: NumberFormatException) {
                mostrarError("El cálculo contiene un importe no válido.")
            } catch (e: IllegalStateException) {
                mostrarError("No se pudo procesar la respuesta.")
            } finally {
                cargando = false
                if (!isFinishing && !isDestroyed) progreso.visibility = View.GONE
            }
        }
    }

    private fun mostrarError(mensaje: String, permitirReintento: Boolean = true) {
        if (isFinishing || isDestroyed) return
        estado.visibility = View.VISIBLE
        estado.text = mensaje
        reintentar.visibility = if (permitirReintento) View.VISIBLE else View.GONE
        contenido.visibility = View.GONE
        progreso.visibility = View.GONE
    }

    private fun mostrarResumen(resumen: ResumenCalculo) {
        if (isFinishing || isDestroyed) return

        moneda = resumen.moneda
        puntos = resumen.periodos
            .map { Punto(it.periodoInicio, BigDecimal(it.ventasBrutas)) }
            .sortedBy { it.fecha }

        val lineas = resumen.lineas
            .map { Linea(it.nombre, BigDecimal(it.ventasBrutas)) }
            .sortedByDescending { it.ventas }

        poner(R.id.detalleCalculo, "Cálculo #${resumen.calculoId}")
        val vigencia = findViewById<TextView>(R.id.detalleVigencia)
        vigencia.text = if (resumen.vigente) "Vigente" else "Desactualizado"
        vigencia.setTextColor(if (resumen.vigente) verde else naranja)
        vigencia.setPadding(dp(10), dp(6), dp(10), dp(6))
        vigencia.background = GradientDrawable().apply {
            setColor(Color.parseColor(if (resumen.vigente) "#203C34" else "#443323"))
            cornerRadius = dp(12).toFloat()
        }

        poner(
            R.id.detalleNotaVigencia,
            if (resumen.vigente) "Resultados del cálculo vigente."
            else "Resultados históricos. No representan necesariamente el presupuesto vigente."
        )
        poner(R.id.detalleVentas, dinero(BigDecimal(resumen.totalVentasBrutas)))
        poner(R.id.detalleUnidades, formato("#,##0").format(resumen.totalUnidades))
        poner(R.id.detalleUnidadMedida, resumen.unidadMedida)
        poner(R.id.detalleCantidadPeriodos, puntos.size.toString())

        mostrarPeriodos()
        mostrarParticipacion(lineas)
        mostrarAnalisis(resumen.vigente, lineas)

        estado.visibility = View.GONE
        contenido.visibility = View.VISIBLE
    }

    private fun mostrarAnalisis(vigente: Boolean, lineas: List<Linea>) {
        val resultado = AnalisisProyeccion.calcular(
            puntos.map { AnalisisProyeccion.Periodo(it.fecha, it.ventas) },
            lineas.map { AnalisisProyeccion.Linea(it.nombre, it.ventas) }
        )

        val tendencia = findViewById<TextView>(R.id.analisisTendencia)
        tendencia.text = when (resultado.tendencia) {
            AnalisisProyeccion.Tendencia.CRECIMIENTO -> "Crecimiento proyectado"
            AnalisisProyeccion.Tendencia.DESCENSO -> "Descenso proyectado"
            AnalisisProyeccion.Tendencia.SIN_CAMBIO -> "Sin cambio entre extremos"
            AnalisisProyeccion.Tendencia.NO_DISPONIBLE -> "Variación no disponible"
        }
        tendencia.setTextColor(when (resultado.tendencia) {
            AnalisisProyeccion.Tendencia.CRECIMIENTO -> verde
            AnalisisProyeccion.Tendencia.DESCENSO -> naranja
            else -> gris
        })

        val primero = resultado.primero
        val ultimo = resultado.ultimo
        val diferencia = resultado.diferencia
        val variacion = resultado.variacion

        poner(
            R.id.analisisVariacion,
            if (variacion != null) signo(variacion) + formato("#,##0.00").format(variacion) + "%"
            else "—"
        )
        poner(
            R.id.analisisRango,
            when {
                !resultado.periodosValidos -> "No hay una secuencia válida de importes no negativos y fechas únicas."
                diferencia == null -> "Se necesitan al menos dos períodos para calcular la variación."
                primero != null && ultimo != null -> {
                    val notaBase = if (variacion == null) " Base inicial cero: no se calcula el porcentaje." else ""
                    "${fechaCompleta(primero.fecha)} → ${fechaCompleta(ultimo.fecha)} · " +
                        signo(diferencia) + dinero(diferencia) + "." + notaBase
                }
                else -> "Sin datos comparables."
            }
        )
        poner(R.id.analisisPromedio, resultado.promedio?.let { dinero(it) } ?: "—")
        poner(R.id.analisisMaximo, resumenExtremos(resultado.maximos))
        poner(R.id.analisisMinimo, resumenExtremos(resultado.minimos))

        val cuota = resultado.cuotaLider
        poner(
            R.id.analisisLinea,
            if (cuota != null && resultado.lideres.isNotEmpty()) {
                resultado.lideres.joinToString(", ") { it.nombre } +
                    " · " + formato("#,##0.00").format(cuota) + "%" +
                    if (resultado.lideres.size > 1) " cada una" else ""
            } else "No hay una distribución positiva para analizar."
        )
        poner(
            R.id.analisisConcentracion,
            when (resultado.concentracionMayoritaria) {
                true -> "Una línea concentra más del 50% de las ventas brutas proyectadas. Revisa sus supuestos de participación."
                false -> "Ninguna línea supera el 50% de las ventas brutas proyectadas."
                null -> "Concentración no disponible."
            }
        )

        val nota = when {
            !vigente -> "Este cálculo es histórico. Actualiza el presupuesto antes de usar sus resultados."
            !resultado.periodosValidos -> "Revisa los datos del cálculo antes de interpretar los indicadores."
            resultado.tendencia == AnalisisProyeccion.Tendencia.DESCENSO ->
                "Revisa los supuestos de ventas de los últimos períodos y contrástalos con los datos históricos."
            resultado.maximos.size == 1 && puntos.size >= 2 ->
                "Revisa la capacidad y disponibilidad previstas para el período de mayor venta."
            else -> "Compara los supuestos de este escenario con los datos históricos y otros escenarios."
        }
        poner(R.id.analisisRecomendacion, nota)
    }

    private fun resumenExtremos(periodos: List<AnalisisProyeccion.Periodo>): String {
        if (periodos.isEmpty()) return "—"
        val primero = periodos.first()
        val fechas = if (periodos.size <= 3) {
            periodos.joinToString(", ") { fechaCompleta(it.fecha) }
        } else {
            "${periodos.size} períodos con el mismo importe"
        }
        return dinero(primero.ventas) + "\n" + fechas
    }

    private fun signo(valor: BigDecimal): String = if (valor.signum() > 0) "+" else ""

    private fun mostrarPeriodos() {
        val lista = findViewById<LinearLayout>(R.id.detalleListaPeriodos)
        lista.removeAllViews()
        filasPeriodos = emptyList()
        grafico.establecerDatos(
            puntos.map { it.ventas.toDouble() },
            puntos.map { fechaCorta(it.fecha) }
        )

        if (puntos.isEmpty()) {
            poner(R.id.detalleImporteSeleccionado, "Sin datos por período")
            poner(R.id.detalleFechaSeleccionada, "")
            anterior.isEnabled = false
            siguiente.isEnabled = false
            return
        }

        filasPeriodos = puntos.mapIndexed { indice, punto ->
            TextView(this).apply {
                text = "${fechaCompleta(punto.fecha)}  ·  ${dinero(punto.ventas)}"
                textSize = 14f
                setPadding(dp(12), dp(13), dp(12), dp(13))
                setOnClickListener { seleccionar(indice) }
                layoutParams = LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.MATCH_PARENT,
                    LinearLayout.LayoutParams.WRAP_CONTENT
                ).apply { topMargin = dp(5) }
                lista.addView(this)
            }
        }
        seleccionar(0)
    }

    private fun seleccionar(indice: Int) {
        if (indice !in puntos.indices) return

        seleccionado = indice
        val punto = puntos[indice]
        poner(R.id.detalleImporteSeleccionado, dinero(punto.ventas))
        poner(R.id.detalleFechaSeleccionada, fechaCompleta(punto.fecha))
        grafico.seleccionar(indice)

        anterior.isEnabled = indice > 0
        siguiente.isEnabled = indice < puntos.lastIndex

        filasPeriodos.forEachIndexed { i, fila ->
            val activa = i == indice
            fila.setTextColor(if (activa) naranja else Color.WHITE)
            fila.isSelected = activa
            fila.background = GradientDrawable().apply {
                setColor(Color.parseColor(if (activa) "#413325" else "#25313E"))
                cornerRadius = dp(10).toFloat()
            }
        }
    }

    private fun mostrarParticipacion(lineas: List<Linea>) {
        val lista = findViewById<LinearLayout>(R.id.detalleListaParticipacion)
        lista.removeAllViews()

        val total = lineas.fold(BigDecimal.ZERO) { suma, linea -> suma.add(linea.ventas) }
        val valido = total.signum() > 0 && lineas.all { it.ventas.signum() >= 0 }

        anillo.visibility = if (valido) View.VISIBLE else View.GONE
        anillo.establecerDatos(
            if (valido) lineas.map { it.ventas.divide(total, 12, RoundingMode.HALF_UP).toFloat() }
            else emptyList()
        )

        poner(
            R.id.detalleNotaParticipacion,
            if (lineas.isEmpty()) "No hay líneas de producto."
            else if (!valido) "No existe una distribución positiva para calcular porcentajes."
            else "Porcentaje de las ventas brutas de cada línea."
        )

        lineas.forEachIndexed { i, linea ->
            val porcentaje = if (valido) {
                formato("0.0").format(
                    linea.ventas.multiply(BigDecimal(100))
                        .divide(total, 6, RoundingMode.HALF_UP)
                ) + "%"
            } else "—"

            val fila = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(0, dp(8), 0, dp(10))
            }

            val encabezado = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = android.view.Gravity.CENTER_VERTICAL
            }

            val marca = View(this).apply {
                background = GradientDrawable().apply {
                    setColor(GraficoParticipacionView.colorDe(i))
                    cornerRadius = dp(4).toFloat()
                }
            }
            encabezado.addView(marca, LinearLayout.LayoutParams(dp(10), dp(10)))

            val nombre = TextView(this).apply {
                text = linea.nombre
                textSize = 15f
                setTextColor(Color.WHITE)
                setTypeface(typeface, Typeface.BOLD)
            }
            encabezado.addView(nombre, LinearLayout.LayoutParams(0, -2, 1f).apply {
                marginStart = dp(10)
            })

            val dato = TextView(this).apply {
                text = porcentaje
                textSize = 14f
                setTextColor(gris)
            }
            encabezado.addView(dato)
            fila.addView(encabezado)

            val importe = TextView(this).apply {
                text = dinero(linea.ventas)
                textSize = 13f
                setTextColor(gris)
                setPadding(dp(20), dp(5), 0, dp(6))
            }
            fila.addView(importe)

            if (valido) {
                val barra = ProgressBar(
                    this, null, android.R.attr.progressBarStyleHorizontal
                ).apply {
                    progressDrawable = androidx.core.content.ContextCompat.getDrawable(
                        this@DetalleProyeccionActivity, R.drawable.sb_progress_track
                    )
                    max = 1000
                    progress = linea.ventas.multiply(BigDecimal(1000))
                        .divide(total, 0, RoundingMode.HALF_UP)
                        .toInt().coerceIn(0, 1000)
                    progressTintList = ColorStateList.valueOf(GraficoParticipacionView.colorDe(i))
                    progressBackgroundTintList = ColorStateList.valueOf(Color.parseColor("#344352"))
                    importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
                }
                fila.addView(barra, LinearLayout.LayoutParams(-1, dp(9)))
            }
            lista.addView(fila)
        }
    }

    private fun poner(id: Int, valor: String) {
        findViewById<TextView>(id).text = valor
    }

    private fun formato(patron: String): DecimalFormat =
        DecimalFormat(patron, DecimalFormatSymbols(Locale("es", "ES"))).apply {
            isGroupingUsed = true
            groupingSize = 3
        }

    private fun dinero(valor: BigDecimal): String = "$moneda ${formato("#,##0.00").format(valor)}"

    private fun fechaCompleta(valor: String): String {
        val partes = valor.substringBefore("T").split("-")
        return if (partes.size == 3) "${partes[2]}/${partes[1]}/${partes[0]}" else valor
    }

    private fun fechaCorta(valor: String): String {
        val partes = valor.substringBefore("T").split("-")
        return if (partes.size == 3) "${partes[2]}/${partes[1]}" else valor
    }

    private fun dp(valor: Int): Int = (valor * resources.displayMetrics.density + 0.5f).toInt()

    private fun configurarInsets() {
        val root = findViewById<View>(R.id.detalleRoot)
        ViewCompat.setOnApplyWindowInsetsListener(root) { view, insets ->
            val barras = insets.getInsets(
                WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout()
            )
            view.setPadding(barras.left, barras.top, barras.right, barras.bottom)
            WindowInsetsCompat.CONSUMED
        }
        ViewCompat.requestApplyInsets(root)
    }

    private fun volverLogin() {
        Sesion.limpiar()
        startActivity(Intent(this, MainPrincipal::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK
        })
        finish()
    }
}
