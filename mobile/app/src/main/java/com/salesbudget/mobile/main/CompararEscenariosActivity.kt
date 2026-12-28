package com.salesbudget.mobile.main

import android.content.Intent
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.os.Bundle
import android.view.View
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.TextView
import com.google.android.material.dialog.MaterialAlertDialogBuilder
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.lifecycle.lifecycleScope
import com.google.android.material.button.MaterialButton
import com.google.gson.JsonParseException
import com.salesbudget.mobile.R
import com.salesbudget.mobile.data.Escenario
import com.salesbudget.mobile.data.RespuestaDatos
import com.salesbudget.mobile.data.ResumenCalculo
import com.salesbudget.mobile.services.RetrofitInstance
import com.salesbudget.mobile.services.RetrofitService
import com.salesbudget.mobile.services.Sesion
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import retrofit2.Response
import java.io.IOException
import java.math.BigDecimal
import java.math.RoundingMode
import java.text.DecimalFormat
import java.text.DecimalFormatSymbols
import java.util.Locale

class CompararEscenariosActivity : AppCompatActivity() {

    companion object {
        const val EXTRA_EMPRESA_ID = "empresa_id"
        const val EXTRA_EMPRESA_NOMBRE = "empresa_nombre"
        const val EXTRA_ESCENARIO_ID = "escenario_id"
    }

    private data class FalloApi(val codigo: Int) : Exception()
    private class DatosInsuficientes(mensaje: String) : Exception(mensaje)

    private lateinit var api: RetrofitService
    private lateinit var autorizacion: String
    private lateinit var botonA: MaterialButton
    private lateinit var botonB: MaterialButton
    private lateinit var comparar: MaterialButton
    private lateinit var recargar: MaterialButton
    private lateinit var estado: TextView
    private lateinit var progreso: ProgressBar
    private lateinit var resultados: LinearLayout

    private val naranja = Color.parseColor("#FFA257")
    private val azul = Color.parseColor("#99BBFF")
    private val gris = Color.parseColor("#B4C1CF")
    private val verde = Color.parseColor("#80DFB0")
    private var empresaId = -1
    private var escenarios = emptyList<Escenario>()
    private var escenarioA: Escenario? = null
    private var escenarioB: Escenario? = null
    private var ocupado = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val token = Sesion.token
        if (token.isNullOrBlank() || Sesion.usuario == null) {
            volverLogin()
            return
        }

        WindowCompat.setDecorFitsSystemWindows(window, false)
        setContentView(R.layout.activity_comparar_escenarios)

        val root = findViewById<View>(R.id.compararRoot)
        ViewCompat.setOnApplyWindowInsetsListener(root) { view, insets ->
            val barras = insets.getInsets(
                WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout()
            )
            view.setPadding(barras.left, barras.top, barras.right, barras.bottom)
            WindowInsetsCompat.CONSUMED
        }
        ViewCompat.requestApplyInsets(root)

        empresaId = intent.getIntExtra(EXTRA_EMPRESA_ID, -1)
        api = RetrofitInstance.getRetrofitService(this)
        autorizacion = "Token $token"

        botonA = findViewById(R.id.compararEscenarioA)
        botonB = findViewById(R.id.compararEscenarioB)
        comparar = findViewById(R.id.compararEjecutar)
        recargar = findViewById(R.id.compararRecargar)
        estado = findViewById(R.id.compararEstado)
        progreso = findViewById(R.id.compararProgreso)
        resultados = findViewById(R.id.compararResultados)
        adaptarTarjetas()

        poner(
            R.id.compararEmpresa,
            intent.getStringExtra(EXTRA_EMPRESA_NOMBRE).orEmpty().ifBlank { "Empresa seleccionada" }
        )
        findViewById<View>(R.id.compararVolver).setOnClickListener { finish() }
        botonA.setOnClickListener { seleccionar(true) }
        botonB.setOnClickListener { seleccionar(false) }
        comparar.setOnClickListener { consultarComparacion() }
        recargar.setOnClickListener { cargarEscenarios() }

        if (empresaId <= 0) {
            estado.text = "Selecciona una empresa desde Inicio."
            recargar.isEnabled = false
            actualizarControles()
            return
        }
        cargarEscenarios()
    }

    private fun actualizarControles() {
        botonA.text = escenarioA?.nombre ?: "Seleccionar escenario A"
        botonB.text = escenarioB?.nombre ?: "Seleccionar escenario B"
        botonA.isEnabled = !ocupado && escenarios.size >= 2
        botonB.isEnabled = !ocupado && escenarios.size >= 2
        comparar.isEnabled = !ocupado && escenarioA != null && escenarioB != null &&
            escenarioA?.id != escenarioB?.id
        recargar.isEnabled = !ocupado && empresaId > 0
    }

    private fun cargarEscenarios() {
        ejecutar("Consultando escenarios…") {
            val anteriorA = escenarioA?.id ?: intent.getIntExtra(EXTRA_ESCENARIO_ID, -1)
            val anteriorB = escenarioB?.id
            escenarios = emptyList()
            escenarioA = null
            escenarioB = null

            escenarios = extraer(api.obtenerEscenarios(autorizacion, empresaId))
            escenarioA = escenarios.firstOrNull { it.id == anteriorA } ?: escenarios.firstOrNull()
            escenarioB = escenarios.firstOrNull { it.id == anteriorB && it.id != escenarioA?.id }
                ?: escenarios.firstOrNull { it.id != escenarioA?.id }

            estado.text = if (escenarios.size < 2) {
                "Necesitas al menos dos escenarios de esta empresa, cada uno con un cálculo vigente."
            } else {
                "Elige dos escenarios y toca Comparar."
            }
        }
    }

    private fun seleccionar(esA: Boolean) {
        if (ocupado) return
        val otro = if (esA) escenarioB else escenarioA
        val disponibles = escenarios.filter { it.id != otro?.id }
        if (disponibles.isEmpty()) return

        MaterialAlertDialogBuilder(this, R.style.ThemeOverlay_SalesBudget_Dialog)
            .setTitle(if (esA) "Escenario A (base)" else "Escenario B")
            .setItems(disponibles.map { it.nombre }.toTypedArray()) { _, i ->
                if (esA) escenarioA = disponibles[i] else escenarioB = disponibles[i]
                resultados.visibility = View.GONE
                estado.text = "Toca Comparar para actualizar los resultados."
                estado.visibility = View.VISIBLE
                actualizarControles()
            }
            .setNegativeButton("Cancelar", null)
            .show()
    }

    private fun consultarComparacion() {
        val a = escenarioA ?: return
        val b = escenarioB ?: return
        if (a.id == b.id) return

        ejecutar("Comparando cálculos vigentes…") {
            val resumenA = consultarVigente(a)
            val resumenB = consultarVigente(b)
            mostrarComparacion(a, resumenA, b, resumenB)
        }
    }

    private suspend fun consultarVigente(escenario: Escenario): ResumenCalculo {
        val calculos = extraer(api.obtenerCalculos(autorizacion, escenario.id))
        val vigente = calculos.firstOrNull { it.vigente }
            ?: throw DatosInsuficientes("«${escenario.nombre}» no tiene un cálculo vigente.")
        val resumen = extraer(api.obtenerResumen(autorizacion, vigente.id))
        if (!resumen.vigente) {
            throw DatosInsuficientes("«${escenario.nombre}» se modificó. Actualiza su cálculo.")
        }
        return resumen
    }

    private fun <T> extraer(respuesta: Response<RespuestaDatos<T>>): T {
        if (!respuesta.isSuccessful) throw FalloApi(respuesta.code())
        return respuesta.body()?.takeIf { it.exito }?.datos ?: throw FalloApi(0)
    }

    private fun ejecutar(mensaje: String, operacion: suspend () -> Unit) {
        if (ocupado) return
        ocupado = true
        resultados.visibility = View.GONE
        estado.visibility = View.VISIBLE
        estado.text = mensaje
        progreso.visibility = View.VISIBLE
        actualizarControles()

        lifecycleScope.launch {
            try {
                operacion()
            } catch (e: CancellationException) {
                throw e
            } catch (e: FalloApi) {
                if (e.codigo == 401) {
                    volverLogin()
                } else {
                    informarError(when (e.codigo) {
                        403 -> "No tienes permiso para consultar estos escenarios."
                        404 -> "Uno de los recursos ya no está disponible."
                        429 -> "Demasiadas solicitudes. Inténtalo más tarde."
                        else -> "No se pudo completar la consulta."
                    })
                }
            } catch (e: DatosInsuficientes) {
                informarError(e.message ?: "Faltan cálculos vigentes.")
            } catch (e: IOException) {
                informarError("No se pudo conectar con SalesBudget.")
            } catch (e: JsonParseException) {
                informarError("La respuesta del servidor no es válida.")
            } catch (e: NumberFormatException) {
                informarError("Uno de los importes no es válido.")
            } catch (e: IllegalStateException) {
                informarError("No se pudo procesar la respuesta.")
            } finally {
                ocupado = false
                if (!isFinishing && !isDestroyed) {
                    progreso.visibility = View.GONE
                    actualizarControles()
                }
            }
        }
    }

    private fun informarError(mensaje: String) {
        if (isFinishing || isDestroyed) return
        resultados.visibility = View.GONE
        estado.visibility = View.VISIBLE
        estado.text = mensaje
    }

    private fun mostrarComparacion(
        a: Escenario,
        ra: ResumenCalculo,
        b: Escenario,
        rb: ResumenCalculo
    ) {
        if (isFinishing || isDestroyed) return

        val ventasA = BigDecimal(ra.totalVentasBrutas)
        val ventasB = BigDecimal(rb.totalVentasBrutas)

        val fechasA = ra.periodos.map { it.periodoInicio }.sorted()
        val fechasB = rb.periodos.map { it.periodoInicio }.sorted()
        val compatibilidad = CompatibilidadEscenarios.evaluar(
            CompatibilidadEscenarios.Condiciones(
                a.tipoPeriodo, ra.moneda, ra.unidadMedida, fechasA
            ),
            CompatibilidadEscenarios.Condiciones(
                b.tipoPeriodo, rb.moneda, rb.unidadMedida, fechasB
            )
        )

        poner(R.id.compararNombreA, a.nombre)
        poner(R.id.compararNombreB, b.nombre)
        // Dividir moneda e importe en líneas evita cortar cantidades en tarjetas estrechas.
        poner(R.id.compararVentasA, "${ra.moneda}\n${formato("#,##0.00").format(ventasA)}")
        poner(R.id.compararVentasB, "${rb.moneda}\n${formato("#,##0.00").format(ventasB)}")
        poner(R.id.compararUnidadesA, "${numero(ra.totalUnidades)} ${ra.unidadMedida}")
        poner(R.id.compararUnidadesB, "${numero(rb.totalUnidades)} ${rb.unidadMedida}")
        poner(R.id.compararPeriodoA, "${a.tipoPeriodo} · ${fechasA.size} períodos")
        poner(R.id.compararPeriodoB, "${b.tipoPeriodo} · ${fechasB.size} períodos")
        poner(R.id.compararFechasA, rangoFechas(fechasA))
        poner(R.id.compararFechasB, rangoFechas(fechasB))
        poner(R.id.compararCalculoA, "Cálculo #${ra.calculoId}")
        poner(R.id.compararCalculoB, "Cálculo #${rb.calculoId}")

        val iguales = compatibilidad.comparable
        val titulo = findViewById<TextView>(R.id.compararCompatTitulo)
        titulo.text = if (iguales) "Escenarios comparables" else "Comparación no equivalente"
        titulo.setTextColor(if (iguales) verde else naranja)
        poner(
            R.id.compararNota,
            if (iguales) {
                "Las condiciones coinciden. Las diferencias muestran B respecto al escenario base A."
            } else {
                "Hay condiciones distintas. Revisa la compatibilidad; se muestran los totales por separado y no se calculan diferencias ni porcentajes."
            }
        )

        criterio(R.id.compararCompatMoneda, "Moneda", ra.moneda, rb.moneda, compatibilidad.moneda)
        criterio(R.id.compararCompatUnidad, "Unidad", ra.unidadMedida, rb.unidadMedida, compatibilidad.unidad)
        criterio(R.id.compararCompatTipo, "Periodicidad", a.tipoPeriodo, b.tipoPeriodo, compatibilidad.tipoPeriodo)
        criterio(R.id.compararCompatHorizonte, "Horizonte", "${fechasA.size} períodos", "${fechasB.size} períodos", compatibilidad.horizonte)
        criterio(R.id.compararCompatFechas, "Fechas de los períodos", "Coinciden", "", compatibilidad.fechas, mostrarValores = false)

        val detalleFechas = findViewById<TextView>(R.id.compararFechasDetalle)
        detalleFechas.visibility = if (compatibilidad.fechas) View.GONE else View.VISIBLE
        detalleFechas.text = "A: ${listaFechas(fechasA)}\nB: ${listaFechas(fechasB)}"

        val diferencia = findViewById<View>(R.id.compararPanelDiferencia)
        val grafico = findViewById<View>(R.id.compararPanelGrafico)
        diferencia.visibility = if (iguales) View.VISIBLE else View.GONE
        grafico.visibility = if (iguales) View.VISIBLE else View.GONE

        if (iguales) {
            val delta = ventasB.subtract(ventasA)
            val importe = findViewById<TextView>(R.id.compararDiferencia)
            importe.text = signo(delta) + dinero(delta, ra.moneda)
            importe.setTextColor(when {
                delta.signum() > 0 -> verde
                delta.signum() < 0 -> naranja
                else -> Color.WHITE
            })
            poner(
                R.id.compararVariacion,
                if (ventasA.signum() > 0) {
                    val porcentaje = delta.multiply(BigDecimal(100))
                        .divide(ventasA, 2, RoundingMode.HALF_UP)
                    signo(porcentaje) + formato("#,##0.00").format(porcentaje) + "% respecto a A"
                } else {
                    "Variación porcentual no disponible: la base A no es positiva."
                }
            )
            val conclusion = when {
                delta.signum() > 0 -> "B proyecta ${dinero(delta.abs(), ra.moneda)} más en ventas brutas que A."
                delta.signum() < 0 -> "B proyecta ${dinero(delta.abs(), ra.moneda)} menos en ventas brutas que A."
                else -> "Ambos escenarios proyectan el mismo importe de ventas brutas."
            }
            poner(R.id.compararConclusion, "$conclusion No indica cuál tendrá mayor utilidad.")
            dibujarPeriodos(ra, rb, fechasA)
        } else {
            findViewById<LinearLayout>(R.id.compararListaBarras).removeAllViews()
        }

        estado.visibility = View.GONE
        resultados.visibility = View.VISIBLE
        val scroll = findViewById<ScrollView>(R.id.compararScroll)
        scroll.post {
            if (!isFinishing && !isDestroyed && resultados.visibility == View.VISIBLE) {
                scroll.smoothScrollTo(0, resultados.top)
            }
        }
    }

    private fun adaptarTarjetas() {
        val tarjetas = findViewById<LinearLayout>(R.id.compararTarjetas)
        val configuracion = resources.configuration
        // En pantallas pequeñas o con texto ampliado, priorizar lectura sin recortes.
        if (configuracion.screenWidthDp >= 360 &&
            configuracion.screenWidthDp / configuracion.fontScale >= 360 &&
            configuracion.fontScale <= 1.2f
        ) return
        tarjetas.orientation = LinearLayout.VERTICAL
        findViewById<TextView>(R.id.compararNombreA).minLines = 1
        findViewById<TextView>(R.id.compararNombreB).minLines = 1
        for (i in 0 until tarjetas.childCount) {
            val tarjeta = tarjetas.getChildAt(i)
            val params = tarjeta.layoutParams as LinearLayout.LayoutParams
            params.width = LinearLayout.LayoutParams.MATCH_PARENT
            params.weight = 0f
            params.marginStart = 0
            params.marginEnd = 0
            params.bottomMargin = if (i == 0) dp(8) else 0
            tarjeta.layoutParams = params
        }
    }

    private fun criterio(
        id: Int,
        etiqueta: String,
        valorA: String,
        valorB: String,
        coincide: Boolean,
        mostrarValores: Boolean = true
    ) {
        val vista = findViewById<TextView>(id)
        vista.setTextColor(if (coincide) verde else naranja)
        vista.text = if (coincide) {
            if (mostrarValores) "$etiqueta: coincide ($valorA)" else "$etiqueta: coinciden"
        } else {
            if (mostrarValores) "$etiqueta: no coincide (A: $valorA · B: $valorB)"
            else "$etiqueta: no coinciden o no son válidas"
        }
    }

    private fun rangoFechas(fechas: List<String>): String {
        val primera = fechas.firstOrNull() ?: return "Sin períodos"
        val ultima = fechas.last()
        return if (primera == ultima) fechaLegible(primera)
        else "${fechaLegible(primera)}\n→ ${fechaLegible(ultima)}"
    }

    private fun listaFechas(fechas: List<String>): String =
        fechas.joinToString(", ") { if (it.isBlank()) "sin fecha" else fechaLegible(it) }
            .ifBlank { "sin períodos" }

    private fun dibujarPeriodos(ra: ResumenCalculo, rb: ResumenCalculo, fechas: List<String>) {
        val contenedor = findViewById<LinearLayout>(R.id.compararListaBarras)
        contenedor.removeAllViews()

        val valoresA = ra.periodos.associate { it.periodoInicio to BigDecimal(it.ventasBrutas) }
        val valoresB = rb.periodos.associate { it.periodoInicio to BigDecimal(it.ventasBrutas) }
        val maximo = (valoresA.values + valoresB.values).maxOrNull() ?: BigDecimal.ZERO
        val negativos = (valoresA.values + valoresB.values).any { it.signum() < 0 }

        fechas.forEach { fecha ->
            val va = valoresA.getValue(fecha)
            val vb = valoresB.getValue(fecha)

            val titulo = TextView(this).apply {
                text = fechaLegible(fecha)
                textSize = 15f
                setTypeface(typeface, Typeface.BOLD)
                setTextColor(Color.WHITE)
                setPadding(0, dp(18), 0, dp(5))
            }
            contenedor.addView(titulo)

            agregarBarra(contenedor, "A", va, ra.moneda, naranja, maximo, !negativos)
            agregarBarra(contenedor, "B", vb, rb.moneda, azul, maximo, !negativos)
        }
    }

    private fun agregarBarra(
        contenedor: LinearLayout,
        etiqueta: String,
        valor: BigDecimal,
        moneda: String,
        color: Int,
        maximo: BigDecimal,
        mostrarBarra: Boolean
    ) {
        val texto = TextView(this).apply {
            text = "$etiqueta  ·  ${dinero(valor, moneda)}"
            textSize = 13f
            setTextColor(color)
            setPadding(0, dp(5), 0, dp(4))
        }
        contenedor.addView(texto)

        if (!mostrarBarra) return

        val barra = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            progressDrawable = androidx.core.content.ContextCompat.getDrawable(
                this@CompararEscenariosActivity, R.drawable.sb_progress_track
            )
            max = 1000
            progress = if (maximo.signum() > 0) {
                valor.multiply(BigDecimal(1000))
                    .divide(maximo, 0, RoundingMode.HALF_UP)
                    .toInt().coerceIn(0, 1000)
            } else 0
            progressTintList = ColorStateList.valueOf(color)
            progressBackgroundTintList = ColorStateList.valueOf(Color.parseColor("#344352"))
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }
        contenedor.addView(barra, LinearLayout.LayoutParams(-1, dp(12)))
    }

    private fun poner(id: Int, texto: String) {
        findViewById<TextView>(id).text = texto
    }

    private fun formato(patron: String) =
        DecimalFormat(patron, DecimalFormatSymbols(Locale("es", "ES")))

    private fun dinero(valor: BigDecimal, moneda: String) =
        "$moneda ${formato("#,##0.00").format(valor)}"

    private fun numero(valor: Number) = formato("#,##0").format(valor)
    private fun signo(valor: BigDecimal) = if (valor.signum() > 0) "+" else ""

    private fun fechaLegible(fecha: String): String {
        val partes = fecha.substringBefore("T").split("-")
        return if (partes.size == 3) "${partes[2]}/${partes[1]}/${partes[0]}" else fecha
    }

    private fun dp(v: Int) = (v * resources.displayMetrics.density + .5f).toInt()

    private fun volverLogin() {
        Sesion.limpiar()
        startActivity(Intent(this, MainPrincipal::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK
        })
        finish()
    }
}
