package com.salesbudget.mobile.main

import android.content.Intent
import android.content.res.ColorStateList
import android.graphics.Color
import android.os.Bundle
import android.view.View
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.lifecycle.lifecycleScope
import com.google.android.material.button.MaterialButton
import com.google.gson.JsonParseException
import com.salesbudget.mobile.R
import com.salesbudget.mobile.data.*
import com.salesbudget.mobile.services.RetrofitInstance
import com.salesbudget.mobile.services.RetrofitService
import com.salesbudget.mobile.services.Sesion
import kotlinx.coroutines.launch
import retrofit2.Response
import java.io.IOException
import java.math.BigDecimal
import java.math.RoundingMode
import java.text.DecimalFormat
import java.text.DecimalFormatSymbols
import java.util.Locale

class DashboardActivity : AppCompatActivity() {

    private lateinit var api: RetrofitService

    private lateinit var autorizacion: String

    private lateinit var btnEmpresa: MaterialButton
    private lateinit var btnEscenario: MaterialButton
    private lateinit var btnActualizar: MaterialButton
    private lateinit var btnSalir: MaterialButton

    private lateinit var estado: TextView
    private lateinit var progreso: ProgressBar
    private lateinit var panel: LinearLayout

    private var empresas = emptyList<Empresa>()
    private var escenarios = emptyList<Escenario>()

    private var empresaActual: Empresa? = null
    private var escenarioActual: Escenario? = null

    private var ocupado = false

    private class ErrorApi(val codigo: Int) : Exception()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val token = Sesion.token
        val usuario = Sesion.usuario

        if (token.isNullOrBlank() || usuario == null) {
            volverLogin()
            return
        }

        WindowCompat.setDecorFitsSystemWindows(window, false)

        setContentView(R.layout.activity_dashboard)

        configurarInsets()

        api = RetrofitInstance.getRetrofitService(this)
        autorizacion = "Token $token"

        btnEmpresa = findViewById(R.id.btnEmpresa)
        btnEscenario = findViewById(R.id.btnEscenario)
        btnActualizar = findViewById(R.id.btnActualizar)
        btnSalir = findViewById(R.id.btnSalir)

        estado = findViewById(R.id.txtEstado)
        progreso = findViewById(R.id.progressDashboard)
        panel = findViewById(R.id.panelResultados)

        val roles = usuario.roles.joinToString(", ")
            .ifEmpty { "Acceso autenticado" }

        findViewById<TextView>(R.id.txtNombreUsuario).text =
            "${usuario.username} · $roles"

        btnEmpresa.setOnClickListener {

            val nombres = empresas.map {
                it.nombre
            }.toTypedArray()

            AlertDialog.Builder(this)
                .setTitle("Seleccionar empresa")
                .setItems(nombres) { _, posicion ->

                    ejecutar {
                        cargarEscenarios(empresas[posicion])
                    }
                }
                .show()
        }

        btnEscenario.setOnClickListener {

            val nombres = escenarios.map {
                it.nombre
            }.toTypedArray()

            AlertDialog.Builder(this)
                .setTitle("Seleccionar escenario")
                .setItems(nombres) { _, posicion ->

                    ejecutar {
                        cargarResumen(escenarios[posicion])
                    }
                }
                .show()
        }

        btnActualizar.setOnClickListener {

            ejecutar {
                cargarEmpresas()
            }
        }

        btnSalir.setOnClickListener {

            AlertDialog.Builder(this)
                .setTitle("Cerrar sesión")
                .setMessage("¿Deseas salir de SalesBudget?")
                .setNegativeButton("Cancelar", null)
                .setPositiveButton("Salir") { _, _ ->

                    ejecutar {
                        cerrarSesion()
                    }
                }
                .show()
        }

        ejecutar {
            cargarEmpresas()
        }
    }

    private fun ejecutar(accion: suspend () -> Unit) {

        if (ocupado) return

        ocupado = true

        actualizarControles()

        progreso.visibility = View.VISIBLE

        lifecycleScope.launch {

            try {

                accion()

            } catch (e: ErrorApi) {

                if (e.codigo == 401) {
                    volverLogin()
                } else {
                    estado.text = when (e.codigo) {
                        403 -> "No tienes permiso para consultar estos datos."
                        404 -> "El recurso no está disponible."
                        else -> "No se pudo completar la consulta."
                    }
                }

            } catch (e: IOException) {

                estado.text =
                    "No se pudo conectar con el servidor."

            } catch (e: JsonParseException) {

                estado.text =
                    "El servidor devolvió datos no válidos."

            } catch (e: NumberFormatException) {

                estado.text =
                    "Se recibió un importe no válido."

            } catch (e: IllegalStateException) {

                estado.text =
                    "No se pudo procesar la respuesta."

            } finally {

                ocupado = false
                progreso.visibility = View.GONE

                actualizarControles()
            }
        }
    }

    private fun actualizarControles() {

        btnEmpresa.isEnabled =
            !ocupado && empresas.isNotEmpty()

        btnEscenario.isEnabled =
            !ocupado && escenarios.isNotEmpty()

        btnActualizar.isEnabled = !ocupado
        btnSalir.isEnabled = !ocupado
    }

    private fun <T> extraer(
        respuesta: Response<RespuestaDatos<T>>
    ): T {

        if (!respuesta.isSuccessful) {
            throw ErrorApi(respuesta.code())
        }

        return respuesta.body()
            ?.takeIf { it.exito }
            ?.datos
            ?: throw ErrorApi(0)
    }

    private suspend fun cargarEmpresas() {

        val empresaAnterior = empresaActual?.id
        val escenarioAnterior = escenarioActual?.id

        panel.visibility = View.GONE

        empresas = emptyList()
        escenarios = emptyList()

        empresaActual = null
        escenarioActual = null

        btnEmpresa.text = "Seleccionar empresa"
        btnEscenario.text = "Seleccionar escenario"

        estado.text = "Consultando empresas..."

        empresas = extraer(
            api.obtenerEmpresas(autorizacion)
        )

        val empresa = empresas.firstOrNull {
            it.id == empresaAnterior
        } ?: empresas.firstOrNull()

        if (empresa == null) {

            estado.text = "No tienes empresas asignadas."

            return
        }

        cargarEscenarios(
            empresa,
            if (empresa.id == empresaAnterior)
                escenarioAnterior
            else null
        )
    }

    private suspend fun cargarEscenarios(
        empresa: Empresa,
        escenarioPreferido: Int? = null
    ) {

        empresaActual = empresa
        escenarioActual = null

        escenarios = emptyList()

        btnEmpresa.text = empresa.nombre
        btnEscenario.text = "Seleccionar escenario"

        panel.visibility = View.GONE

        estado.text = "Consultando escenarios..."

        escenarios = extraer(
            api.obtenerEscenarios(
                autorizacion,
                empresa.id
            )
        )

        val escenario = escenarios.firstOrNull {
            it.id == escenarioPreferido
        } ?: escenarios.firstOrNull()

        if (escenario == null) {

            estado.text =
                "Esta empresa todavía no tiene escenarios."

            return
        }

        cargarResumen(escenario)
    }

    private suspend fun cargarResumen(
        escenario: Escenario
    ) {

        escenarioActual = escenario

        btnEscenario.text = escenario.nombre

        panel.visibility = View.GONE

        estado.text = "Consultando presupuesto..."

        val calculos = extraer(
            api.obtenerCalculos(
                autorizacion,
                escenario.id
            )
        )

        val vigente = calculos.firstOrNull {
            it.vigente
        }

        if (vigente == null) {

            estado.text =
                "Este escenario no tiene un cálculo vigente."

            return
        }

        val resumen = extraer(
            api.obtenerResumen(
                autorizacion,
                vigente.id
            )
        )

        if (!resumen.vigente) {

            estado.text =
                "El cálculo se ha desactualizado. Actualiza los datos."

            return
        }

        mostrarResumen(resumen, escenario)
    }

    private fun mostrarResumen(
        resumen: ResumenCalculo,
        escenario: Escenario
    ) {

        findViewById<TextView>(R.id.txtVentas).text =
            dinero(
                BigDecimal(resumen.totalVentasBrutas),
                resumen.moneda
            )

        findViewById<TextView>(R.id.txtUnidades).text =
            DecimalFormat(
                "#,##0",
                DecimalFormatSymbols(Locale("es", "ES"))
            ).format(resumen.totalUnidades)

        findViewById<TextView>(R.id.txtUnidadMedida).text =
            resumen.unidadMedida

        findViewById<TextView>(R.id.txtPeriodos).text =
            resumen.periodos.size.toString()

        findViewById<TextView>(R.id.txtTipoPeriodo).text =
            escenario.tipoPeriodo.replaceFirstChar {
                it.uppercase()
            }

        val periodos = resumen.periodos.map {

            fecha(it.periodoInicio) to
                    BigDecimal(it.ventasBrutas)
        }

        dibujarBarras(
            findViewById(R.id.contenedorPeriodos),
            periodos,
            resumen.moneda
        )

        val lineas = resumen.lineas.map {

            it.nombre to BigDecimal(it.ventasBrutas)
        }

        dibujarBarras(
            findViewById(R.id.contenedorLineas),
            lineas,
            resumen.moneda
        )

        estado.text =
            "Cálculo #${resumen.calculoId} · Vigente"

        panel.visibility = View.VISIBLE
    }

    private fun dibujarBarras(
        contenedor: LinearLayout,
        datos: List<Pair<String, BigDecimal>>,
        moneda: String
    ) {

        contenedor.removeAllViews()

        val maximo = datos.map {
            it.second
        }.maxOrNull() ?: BigDecimal.ZERO

        datos.forEach { (nombre, valor) ->

            val fila = LinearLayout(this).apply {

                orientation = LinearLayout.HORIZONTAL

                layoutParams = LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.MATCH_PARENT,
                    LinearLayout.LayoutParams.WRAP_CONTENT
                ).apply {
                    topMargin = dp(18)
                }
            }

            val etiqueta = TextView(this).apply {

                text = nombre

                textSize = 13f

                setTextColor(Color.parseColor("#AEB7C3"))

                layoutParams = LinearLayout.LayoutParams(
                    0,
                    LinearLayout.LayoutParams.WRAP_CONTENT,
                    1f
                )
            }

            val monto = TextView(this).apply {

                text = dinero(valor, moneda)

                textSize = 13f

                setTextColor(Color.WHITE)
            }

            fila.addView(etiqueta)
            fila.addView(monto)

            contenedor.addView(fila)

            val barra = ProgressBar(
                this,
                null,
                android.R.attr.progressBarStyleHorizontal
            ).apply {

                max = 1000

                progress = if (maximo.signum() > 0) {

                    valor.multiply(BigDecimal(1000))
                        .divide(maximo, 0, RoundingMode.HALF_UP)
                        .toInt()
                        .coerceIn(0, 1000)

                } else {
                    0
                }

                progressTintList = ColorStateList.valueOf(
                    Color.parseColor("#FF984F")
                )

                progressBackgroundTintList =
                    ColorStateList.valueOf(
                        Color.parseColor("#39424E")
                    )

                layoutParams = LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.MATCH_PARENT,
                    dp(12)
                ).apply {
                    topMargin = dp(6)
                }
            }

            contenedor.addView(barra)
        }
    }

    private fun dinero(
        valor: BigDecimal,
        moneda: String
    ): String {

        val formato = DecimalFormat(
            "#,##0.00",
            DecimalFormatSymbols(Locale("es", "ES"))
        )

        return "$moneda ${formato.format(valor)}"
    }

    private fun fecha(valor: String): String {

        val partes = valor.split("-")

        return if (partes.size == 3) {
            "${partes[2]}/${partes[1]}/${partes[0]}"
        } else {
            valor
        }
    }

    private fun dp(valor: Int): Int {

        return (valor * resources.displayMetrics.density)
            .toInt()
    }

    private suspend fun cerrarSesion() {

        val respuesta = api.logout(autorizacion)

        if (
            respuesta.code() == 401 ||
            respuesta.isSuccessful &&
            respuesta.body()?.exito == true
        ) {

            volverLogin()

        } else {

            throw ErrorApi(respuesta.code())
        }
    }

    private fun volverLogin() {

        Sesion.limpiar()

        startActivity(
            Intent(this, MainPrincipal::class.java).apply {

                flags = Intent.FLAG_ACTIVITY_NEW_TASK or
                        Intent.FLAG_ACTIVITY_CLEAR_TASK
            }
        )

        finish()
    }

    private fun configurarInsets() {

        val root = findViewById<View>(R.id.dashboardRoot)

        val left = root.paddingLeft
        val top = root.paddingTop
        val right = root.paddingRight
        val bottom = root.paddingBottom

        ViewCompat.setOnApplyWindowInsetsListener(root) { view, insets ->

            val barras = insets.getInsets(
                WindowInsetsCompat.Type.systemBars() or
                        WindowInsetsCompat.Type.displayCutout()
            )

            view.setPadding(
                left + barras.left,
                top + barras.top,
                right + barras.right,
                bottom + barras.bottom
            )

            insets
        }
    }
}