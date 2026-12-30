package com.salesbudget.mobile.main

import android.content.Intent
import android.content.res.ColorStateList
import android.graphics.Color
import android.os.Bundle
import android.view.View
import android.widget.LinearLayout
import android.widget.ProgressBar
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
import com.salesbudget.mobile.data.*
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
import com.google.android.material.bottomnavigation.BottomNavigationView
import android.graphics.drawable.GradientDrawable

class DashboardActivity : AppCompatActivity() {

    private var calculosActuales = emptyList<CalculoGuardado>()

    private lateinit var api: RetrofitService

    private lateinit var autorizacion: String

    private lateinit var btnEmpresa: MaterialButton
    private lateinit var btnEscenario: MaterialButton
    private lateinit var btnActualizar: MaterialButton
    private lateinit var btnSalir: MaterialButton

    private lateinit var estado: TextView
    private lateinit var progreso: ProgressBar
    private lateinit var panel: LinearLayout
    private lateinit var skeleton: View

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
        skeleton = findViewById(R.id.skeletonDashboard)

        val roles = usuario.roles.joinToString(", ")
            .ifEmpty { "Acceso autenticado" }

        findViewById<TextView>(R.id.txtNombreUsuario).text =
            "${usuario.username} · $roles"

        btnEmpresa.setOnClickListener {

            val nombres = empresas.map {
                it.nombre
            }.toTypedArray()

            MaterialAlertDialogBuilder(this, R.style.ThemeOverlay_SalesBudget_Dialog)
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

            MaterialAlertDialogBuilder(this, R.style.ThemeOverlay_SalesBudget_Dialog)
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

            MaterialAlertDialogBuilder(this, R.style.ThemeOverlay_SalesBudget_Dialog)
                .setIcon(R.drawable.sb_ic_logout)
                .setTitle("Cerrar sesión")
                .setMessage("¿Deseas salir de SalesBudget? Deberás iniciar sesión para volver a consultar tus presupuestos.")
                .setNegativeButton("Cancelar", null)
                .setPositiveButton("Cerrar sesión") { _, _ ->

                    ejecutar(mostrarErrorEnDialogo = true, mostrarSkeleton = false) {
                        cerrarSesion()
                    }
                }
                .show()

        }
        configurarNavegacion()

        findViewById<MaterialButton>(R.id.btnCompararEscenarios).setOnClickListener {
            val empresa = empresaActual ?: return@setOnClickListener
            if (!ocupado) {
                startActivity(
                    Intent(this, CompararEscenariosActivity::class.java)
                        .putExtra(CompararEscenariosActivity.EXTRA_EMPRESA_ID, empresa.id)
                        .putExtra(CompararEscenariosActivity.EXTRA_EMPRESA_NOMBRE, empresa.nombre)
                        .putExtra(
                            CompararEscenariosActivity.EXTRA_ESCENARIO_ID,
                            escenarioActual?.id ?: -1
                        )
                )
            }
        }

        ejecutar {
            cargarEmpresas()
        }
    }

    private fun configurarNavegacion() {

        val nav = findViewById<BottomNavigationView>(
            R.id.navInferior
        )

        val inicio = findViewById<View>(
            R.id.scrollInicio
        )

        val proyecciones = findViewById<View>(
            R.id.scrollProyecciones
        )

        val perfil = findViewById<View>(
            R.id.scrollPerfil
        )

        val colores = ColorStateList(
            arrayOf(
                intArrayOf(android.R.attr.state_checked),
                intArrayOf()
            ),
            intArrayOf(
                Color.parseColor("#FFA257"),
                Color.parseColor("#B4C1CF")
            )
        )

        nav.itemIconTintList = colores
        nav.itemTextColor = colores

        findViewById<TextView>(R.id.txtPerfilUsuario).text =
            Sesion.usuario?.username ?: ""

        findViewById<TextView>(R.id.txtPerfilRol).text =
            Sesion.usuario?.roles
                ?.joinToString(", ")
                ?.ifEmpty { "Acceso autenticado" }
                ?: "Acceso autenticado"

        findViewById<MaterialButton>(
            R.id.btnSalirPerfil
        ).setOnClickListener {
            btnSalir.performClick()
        }

        nav.setOnItemSelectedListener { item ->

            inicio.visibility =
                if (item.itemId == R.id.nav_inicio)
                    View.VISIBLE else View.GONE

            proyecciones.visibility =
                if (item.itemId == R.id.nav_proyecciones)
                    View.VISIBLE else View.GONE

            perfil.visibility =
                if (item.itemId == R.id.nav_perfil)
                    View.VISIBLE else View.GONE

            if (item.itemId == R.id.nav_proyecciones) {
                mostrarHistorial()
            }

            true
        }

        nav.selectedItemId = R.id.nav_inicio
    }

    private fun ejecutar(
        mostrarErrorEnDialogo: Boolean = false,
        mostrarSkeleton: Boolean = true,
        accion: suspend () -> Unit
    ) {

        if (ocupado) return

        ocupado = true

        actualizarControles()

        if (mostrarSkeleton) {
            panel.visibility = View.GONE
            progreso.visibility = View.GONE
            skeleton.visibility = View.VISIBLE
        } else {
            skeleton.visibility = View.GONE
            progreso.visibility = View.VISIBLE
        }

        lifecycleScope.launch {

            try {

                accion()

            } catch (e: ErrorApi) {

                if (e.codigo == 401) {
                    volverLogin()
                } else {
                    val mensaje = when (e.codigo) {
                        403 -> "No tienes permiso para consultar estos datos."
                        404 -> "El recurso no está disponible."
                        429 -> "Demasiadas solicitudes. Inténtalo más tarde."
                        else -> "No se pudo completar la consulta."
                    }
                    informarError(mensaje, mostrarErrorEnDialogo)
                }

            } catch (e: IOException) {

                informarError(
                    "No se pudo conectar con el servidor.",
                    mostrarErrorEnDialogo
                )

            } catch (e: JsonParseException) {

                informarError(
                    "El servidor devolvió datos no válidos.",
                    mostrarErrorEnDialogo
                )

            } catch (e: NumberFormatException) {

                informarError(
                    "Se recibió un importe no válido.",
                    mostrarErrorEnDialogo
                )

            } catch (e: CancellationException) {

                throw e

            } catch (e: IllegalStateException) {

                informarError(
                    "No se pudo procesar la respuesta.",
                    mostrarErrorEnDialogo
                )

            } finally {

                ocupado = false

                if (!isFinishing && !isDestroyed) {
                    skeleton.visibility = View.GONE
                    progreso.visibility = View.GONE
                    actualizarControles()
                }
            }
        }
    }

    private fun informarError(mensaje: String, secundario: Boolean) {

        if (isFinishing || isDestroyed) return

        if (!secundario) estado.text = mensaje

        val nav = findViewById<BottomNavigationView>(R.id.navInferior)

        if (secundario || nav.selectedItemId != R.id.nav_inicio) {
            MaterialAlertDialogBuilder(this, R.style.ThemeOverlay_SalesBudget_Dialog)
                .setTitle("SalesBudget")
                .setMessage(mensaje)
                .setPositiveButton("Aceptar", null)
                .show()
        }
    }

    private fun actualizarControles() {

        btnEmpresa.isEnabled =
            !ocupado && empresas.isNotEmpty()

        btnEscenario.isEnabled =
            !ocupado && escenarios.isNotEmpty()

        btnActualizar.isEnabled = !ocupado
        btnSalir.isEnabled = !ocupado

        findViewById<MaterialButton>(R.id.btnSalirPerfil).isEnabled =
            !ocupado

        findViewById<MaterialButton>(R.id.btnCompararEscenarios).isEnabled =
            !ocupado && empresaActual != null

        mostrarHistorial()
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
        calculosActuales = emptyList()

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

        calculosActuales = emptyList()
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

        calculosActuales = emptyList()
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

        calculosActuales = calculos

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

        skeleton.visibility = View.GONE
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

                setTextColor(Color.parseColor("#B4C1CF"))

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

                progressDrawable = androidx.core.content.ContextCompat.getDrawable(
                    this@DashboardActivity, R.drawable.sb_progress_track
                )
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
                    Color.parseColor("#FFA257")
                )

                progressBackgroundTintList =
                    ColorStateList.valueOf(
                        Color.parseColor("#344352")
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

    private fun mostrarHistorial() {

        val lista = findViewById<LinearLayout>(R.id.listaHistorial)
        val mensaje = findViewById<TextView>(R.id.txtEstadoHistorial)

        findViewById<TextView>(R.id.txtEscenarioHistorial).text =
            escenarioActual?.nombre
                ?: empresaActual?.nombre
                ?: "Selecciona una empresa y un escenario en Inicio"

        lista.removeAllViews()

        if (ocupado) {
            mensaje.text = "Consultando información…"
            return
        }

        if (calculosActuales.isEmpty()) {
            mensaje.text = estado.text.toString().ifBlank {
                "No hay cálculos disponibles."
            }
            return
        }

        mensaje.text = "${calculosActuales.size} cálculos guardados"

        calculosActuales.forEach { calculo ->

            val tarjeta = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL

                background = GradientDrawable().apply {
                    setColor(Color.parseColor("#1B2530"))
                    cornerRadius = dp(22).toFloat()
                    setStroke(dp(1), Color.parseColor("#344352"))
                }

                setPadding(dp(18), dp(18), dp(18), dp(18))

                layoutParams = LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.MATCH_PARENT,
                    LinearLayout.LayoutParams.WRAP_CONTENT
                ).apply {
                    bottomMargin = dp(14)
                }
            }

            val titulo = TextView(this).apply {
                text = "Cálculo #${calculo.id}"
                textSize = 20f
                setTypeface(typeface, android.graphics.Typeface.BOLD)
                setTextColor(Color.parseColor("#F6F8FB"))
            }

            val vigencia = TextView(this).apply {
                text = if (calculo.vigente) "Vigente" else "Desactualizado"
                setTextColor(
                    Color.parseColor(
                        if (calculo.vigente) "#80DFB0" else "#FFC07E"
                    )
                )
                textSize = 12f
                setTypeface(typeface, android.graphics.Typeface.BOLD)
                setPadding(dp(10), dp(6), dp(10), dp(6))
                background = GradientDrawable().apply {
                    setColor(Color.parseColor(if (calculo.vigente) "#203C34" else "#443323"))
                    cornerRadius = dp(12).toFloat()
                }
            }

            val cabecera = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = android.view.Gravity.CENTER_VERTICAL
                addView(titulo, LinearLayout.LayoutParams(0, -2, 1f))
                addView(vigencia, LinearLayout.LayoutParams(-2, -2))
            }

            val detalle = TextView(this).apply {
                text = "Fecha: ${fecha(calculo.fecha.substringBefore("T"))}" +
                    "\nProyección: ${unidades(calculo.totalProyectado)} " +
                    (empresaActual?.unidadMedida ?: "unidades")

                textSize = 14f
                setTextColor(Color.parseColor("#B4C1CF"))
                setPadding(0, dp(12), 0, dp(12))
            }

            val boton = MaterialButton(this).apply {
                text = "Ver detalle"
                setAllCaps(false)
                setTextColor(Color.parseColor("#11161D"))

                backgroundTintList = ColorStateList.valueOf(
                    Color.parseColor("#FFA257")
                )
                cornerRadius = dp(15)
                minHeight = dp(50)
                setTypeface(typeface, android.graphics.Typeface.BOLD)

                setOnClickListener {
                    if (!ocupado) {
                        startActivity(
                            Intent(this@DashboardActivity, DetalleProyeccionActivity::class.java)
                                .putExtra(DetalleProyeccionActivity.EXTRA_CALCULO_ID, calculo.id)
                                .putExtra(
                                    DetalleProyeccionActivity.EXTRA_ESCENARIO,
                                    escenarioActual?.nombre.orEmpty()
                                )
                        )
                    }
                }
            }

            tarjeta.addView(cabecera)
            tarjeta.addView(detalle)
            tarjeta.addView(boton)
            lista.addView(tarjeta)
        }
    }

    private fun unidades(valor: Number): String =
        DecimalFormat(
            "#,##0",
            DecimalFormatSymbols(Locale("es", "ES"))
        ).format(valor)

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

            WindowInsetsCompat.CONSUMED
        }

        ViewCompat.requestApplyInsets(root)
    }
}
