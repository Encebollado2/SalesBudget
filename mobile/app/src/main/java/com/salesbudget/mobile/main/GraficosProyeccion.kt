package com.salesbudget.mobile.main

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.Shader
import android.util.AttributeSet
import android.view.MotionEvent
import android.view.View
import java.text.DecimalFormat
import java.text.DecimalFormatSymbols
import java.util.Locale
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/**
 * Gráfico de línea basado en los importes del servidor.
 * Se dibuja con un eje Y que incluye cero y permite elegir un período.
 */
class GraficoVentasView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
    defStyleAttr: Int = 0
) : View(context, attrs, defStyleAttr) {

    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val naranja = Color.parseColor("#FFA257")
    private val gris = Color.parseColor("#B4C1CF")
    private val rejilla = Color.parseColor("#344352")
    private var datos = emptyList<Double>()
    private var etiquetas = emptyList<String>()
    private var seleccionado = 0
    private var plot = RectF()
    private var toqueX = 0f
    private var toqueY = 0f

    var alSeleccionar: ((Int) -> Unit)? = null

    init {
        isClickable = true
        contentDescription = "Gráfico de ventas. Puedes elegir un punto o usar los controles de período."
    }

    fun establecerDatos(ventas: List<Double>, fechas: List<String>) {
        datos = if (ventas.size == fechas.size && ventas.all { it.isFinite() }) ventas else emptyList()
        etiquetas = if (datos.isNotEmpty()) fechas else emptyList()
        seleccionado = 0
        invalidate()
    }

    fun seleccionar(indice: Int) {
        if (indice !in datos.indices) return
        seleccionado = indice
        contentDescription = "Gráfico de ventas. Período seleccionado: ${etiquetas[indice]}."
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        paint.shader = null
        paint.style = Paint.Style.FILL
        paint.textSize = sp(11f)
        paint.color = gris
        paint.textAlign = Paint.Align.CENTER

        if (datos.isEmpty()) {
            canvas.drawText("Sin datos para graficar", width / 2f, height / 2f, paint)
            return
        }

        val minimo = min(0.0, datos.minOrNull() ?: 0.0)
        val maximo = max(0.0, datos.maxOrNull() ?: 0.0)
        val techo = if (maximo == minimo) 1.0 else maximo
        val rango = techo - minimo
        val ticks = (0..4).map { techo - rango * it / 4.0 }

        val margen = (ticks.maxOfOrNull { paint.measureText(compacto(it)) } ?: 0f) + dp(11f)
        plot = RectF(margen, dp(14f), width - dp(19f), height - dp(30f))
        if (plot.width() <= dp(10f) || plot.height() <= dp(10f)) return

        fun x(i: Int): Float =
            if (datos.size == 1) plot.centerX()
            else plot.left + plot.width() * i / datos.lastIndex

        fun y(valor: Double): Float =
            plot.bottom - ((valor - minimo) / rango).toFloat() * plot.height()

        ticks.forEach { valor ->
            val posY = y(valor)
            paint.color = rejilla
            paint.strokeWidth = dp(1f)
            canvas.drawLine(plot.left, posY, plot.right, posY, paint)
            paint.color = gris
            paint.textAlign = Paint.Align.RIGHT
            canvas.drawText(compacto(valor), plot.left - dp(6f), posY + dp(4f), paint)
        }

        val paso = max(1, (datos.size - 1 + 3) / 4)
        val visibles = (datos.indices step paso).toMutableList()
        if (datos.lastIndex !in visibles) {
            if (visibles.size > 1 && datos.lastIndex - visibles.last() < paso / 2.0) {
                visibles.removeAt(visibles.lastIndex)
            }
            visibles.add(datos.lastIndex)
        }
        paint.color = gris
        paint.textAlign = Paint.Align.CENTER
        // Evita la superposición de fechas cuando hay muchos períodos.
        var finalAnterior = -Float.MAX_VALUE
        visibles.forEach { indice ->
            val etiqueta = etiquetas[indice]
            val centro = x(indice).coerceIn(
                paint.measureText(etiqueta) / 2f,
                max(paint.measureText(etiqueta) / 2f, width - paint.measureText(etiqueta) / 2f)
            )
            val inicioActual = centro - paint.measureText(etiqueta) / 2f
            if (inicioActual > finalAnterior + dp(5f)) {
                canvas.drawText(etiqueta, centro, height - dp(8f), paint)
                finalAnterior = centro + paint.measureText(etiqueta) / 2f
            }
        }

        val curva = Path().apply {
            moveTo(x(0), y(datos[0]))
            for (i in 1 until datos.size) lineTo(x(i), y(datos[i]))
        }

        if (datos.size > 1) {
            val area = Path(curva).apply {
                lineTo(x(datos.lastIndex), y(0.0))
                lineTo(x(0), y(0.0))
                close()
            }
            paint.shader = LinearGradient(
                0f, plot.top, 0f, plot.bottom,
                Color.parseColor("#55FFA257"), Color.parseColor("#08FFA257"),
                Shader.TileMode.CLAMP
            )
            paint.style = Paint.Style.FILL
            canvas.drawPath(area, paint)
            paint.shader = null

            paint.color = naranja
            paint.style = Paint.Style.STROKE
            paint.strokeJoin = Paint.Join.ROUND
            paint.strokeCap = Paint.Cap.ROUND
            paint.strokeWidth = dp(3f)
            canvas.drawPath(curva, paint)
        }

        paint.style = Paint.Style.FILL
        paint.color = naranja
        if (datos.size <= 40) {
            datos.forEachIndexed { i, valor -> canvas.drawCircle(x(i), y(valor), dp(3f), paint) }
        }

        val indice = seleccionado.coerceIn(datos.indices)
        val sx = x(indice)
        val sy = y(datos[indice])

        paint.color = Color.parseColor("#88FFA257")
        paint.strokeWidth = dp(1f)
        canvas.drawLine(sx, plot.top, sx, plot.bottom, paint)
        paint.color = Color.parseColor("#1B2530")
        canvas.drawCircle(sx, sy, dp(7f), paint)
        paint.color = naranja
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = dp(2.5f)
        canvas.drawCircle(sx, sy, dp(6f), paint)
        paint.style = Paint.Style.FILL
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        if (datos.isEmpty() || plot.width() <= 0) return false
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                toqueX = event.x
                toqueY = event.y
                return true
            }
            MotionEvent.ACTION_UP -> {
                if (abs(event.y - toqueY) > dp(30f) || abs(event.x - toqueX) > dp(30f)) {
                    return true
                }
                val indice = if (datos.size == 1) 0 else {
                    (((event.x - plot.left) / plot.width()) * datos.lastIndex)
                        .roundToInt().coerceIn(datos.indices)
                }
                alSeleccionar?.invoke(indice)
                performClick()
                return true
            }
            MotionEvent.ACTION_CANCEL -> return true
        }
        return true
    }

    override fun performClick(): Boolean {
        super.performClick()
        return true
    }

    private fun compacto(valor: Double): String {
        val f = DecimalFormat("0.#", DecimalFormatSymbols(Locale("es", "EC")))
        return when {
            abs(valor) >= 1_000_000_000 -> f.format(valor / 1_000_000_000) + " mil M"
            abs(valor) >= 1_000_000 -> f.format(valor / 1_000_000) + " M"
            abs(valor) >= 1_000 -> f.format(valor / 1_000) + " mil"
            else -> f.format(valor)
        }
    }

    private fun dp(v: Float): Float = v * resources.displayMetrics.density
    private fun sp(v: Float): Float = v * resources.displayMetrics.scaledDensity
}

/** Distribución de ventas brutas, con leyenda accesible fuera del gráfico. */
class GraficoParticipacionView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
    defStyleAttr: Int = 0
) : View(context, attrs, defStyleAttr) {

    companion object {
        private val COLORES = intArrayOf(
            Color.parseColor("#FFA257"),
            Color.parseColor("#80DFB0"),
            Color.parseColor("#99BBFF"),
            Color.parseColor("#D8A7F4"),
            Color.parseColor("#F6D17A"),
            Color.parseColor("#9EB4BF")
        )

        fun colorDe(indice: Int): Int = COLORES[indice % COLORES.size]
    }

    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private var partes = emptyList<Float>()

    init {
        importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO
    }

    fun establecerDatos(proporciones: List<Float>) {
        partes = proporciones.map { if (it.isFinite()) it.coerceAtLeast(0f) else 0f }
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val suma = partes.sum()
        if (suma <= 0f) return

        val grosor = dp(22f)
        val radio = min(width, height) / 2f - grosor / 2f - dp(13f)
        if (radio <= 0f) return

        val cx = width / 2f
        val cy = height / 2f
        val rect = RectF(cx - radio, cy - radio, cx + radio, cy + radio)

        paint.style = Paint.Style.STROKE
        paint.strokeWidth = grosor
        paint.strokeCap = Paint.Cap.BUTT
        var inicio = -90f
        partes.forEachIndexed { i, parte ->
            val angulo = parte / suma * 360f
            if (angulo > 0f) {
                paint.color = colorDe(i)
                canvas.drawArc(rect, inicio, angulo, false, paint)
                inicio += angulo
            }
        }

        paint.style = Paint.Style.FILL
        paint.color = Color.WHITE
        paint.textSize = sp(25f)
        paint.textAlign = Paint.Align.CENTER
        canvas.drawText("100%", cx, cy + dp(4f), paint)
        paint.color = Color.parseColor("#B4C1CF")
        paint.textSize = sp(12f)
        canvas.drawText("Ventas por línea", cx, cy + dp(23f), paint)
    }

    private fun dp(v: Float): Float = v * resources.displayMetrics.density
    private fun sp(v: Float): Float = v * resources.displayMetrics.scaledDensity
}
