package com.salesbudget.mobile.main

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.pdf.PdfRenderer
import android.net.Uri
import android.os.Bundle
import android.os.ParcelFileDescriptor
import android.view.View
import android.widget.ImageView
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.lifecycle.lifecycleScope
import com.google.android.material.button.MaterialButton
import com.salesbudget.mobile.R
import com.salesbudget.mobile.services.RetrofitInstance
import com.salesbudget.mobile.services.Sesion
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.ResponseBody
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import kotlin.math.roundToInt

class ReportePdfActivity : AppCompatActivity() {

    companion object {
        private const val EXTRA_CALCULO = "sb_reporte_calculo"
        private const val EXTRA_TIPO = "sb_reporte_tipo"
        private const val EXTRA_GUARDAR = "sb_reporte_guardar"
        private const val MAX_BYTES = 25L * 1024 * 1024

        internal fun abrir(
            context: Context,
            calculoId: Int,
            tipo: TipoReporte,
            guardar: Boolean
        ) {
            context.startActivity(Intent(context, ReportePdfActivity::class.java).apply {
                putExtra(EXTRA_CALCULO, calculoId)
                putExtra(EXTRA_TIPO, tipo.name)
                putExtra(EXTRA_GUARDAR, guardar)
            })
        }
    }

    private class ErrorHttp(val codigo: Int) : IOException()
    private class PdfInvalido : IOException()
    private class PdfDemasiadoGrande : IOException()
    private data class Pagina(val bitmap: Bitmap, val total: Int)

    private lateinit var tipo: TipoReporte
    private var calculoId = -1
    private lateinit var imagen: ImageView
    private lateinit var progreso: ProgressBar
    private lateinit var estado: TextView
    private lateinit var pie: TextView
    private lateinit var anterior: MaterialButton
    private lateinit var siguiente: MaterialButton
    private lateinit var guardar: MaterialButton
    private lateinit var reintentar: MaterialButton
    private lateinit var acciones: View
    private var archivo: File? = null
    private var pagina = 0
    private var totalPaginas = 0
    private var ocupado = false
    private var listo = false
    private var iniciarGuardado = false
    private var seleccionandoDestino = false

    private val selectorDestino = registerForActivityResult(
        ActivityResultContracts.CreateDocument("application/pdf")
    ) { uri ->
        seleccionandoDestino = false
        if (uri != null) guardarEn(uri)
        else if (::estado.isInitialized) {
            cambiarCarga(false, "Guardado cancelado.")
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Sesion.token.isNullOrBlank() || Sesion.usuario == null) {
            volverLogin()
            return
        }
        calculoId = intent.getIntExtra(EXTRA_CALCULO, -1)
        val recibido = TipoReporte.values().firstOrNull {
            it.name == intent.getStringExtra(EXTRA_TIPO)
        }
        if (calculoId <= 0 || recibido == null) {
            finish()
            return
        }
        tipo = recibido
        iniciarGuardado = savedInstanceState == null &&
            intent.getBooleanExtra(EXTRA_GUARDAR, false)

        WindowCompat.setDecorFitsSystemWindows(window, false)
        setContentView(R.layout.activity_reporte_pdf)
        val root = findViewById<View>(R.id.sbPdfRoot)
        ViewCompat.setOnApplyWindowInsetsListener(root) { view, insets ->
            val bars = insets.getInsets(
                WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout()
            )
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            WindowInsetsCompat.CONSUMED
        }
        ViewCompat.requestApplyInsets(root)
        imagen = findViewById(R.id.sbPdfImagen)
        progreso = findViewById(R.id.sbPdfProgreso)
        estado = findViewById(R.id.sbPdfEstado)
        pie = findViewById(R.id.sbPdfPagina)
        anterior = findViewById(R.id.sbPdfAnterior)
        siguiente = findViewById(R.id.sbPdfSiguiente)
        guardar = findViewById(R.id.sbPdfGuardar)
        reintentar = findViewById(R.id.sbPdfReintentar)
        acciones = findViewById(R.id.sbPdfAcciones)
        findViewById<TextView>(R.id.sbPdfTitulo).text = tipo.titulo
        findViewById<TextView>(R.id.sbPdfCalculo).text = "Cálculo #$calculoId"
        findViewById<View>(R.id.sbPdfVolver).setOnClickListener { finish() }
        anterior.setOnClickListener { mostrarPagina(pagina - 1) }
        siguiente.setOnClickListener { mostrarPagina(pagina + 1) }
        guardar.setOnClickListener { elegirDestino() }
        reintentar.setOnClickListener { cargar() }
        actualizarAcciones()
        cargar()
    }

    private fun cargar() {
        if (ocupado || isFinishing || isDestroyed) return
        val token = Sesion.token
        if (token.isNullOrBlank()) {
            volverLogin()
            return
        }
        listo = false
        totalPaginas = 0
        imagen.setImageDrawable(null)
        archivo?.delete()
        archivo = null
        reintentar.visibility = View.GONE
        cambiarCarga(true, "Solicitando reporte al servidor…")

        lifecycleScope.launch {
            var temporal: File? = null
            try {
                // The only request path uses the existing Retrofit base URL.
                val api = RetrofitInstance.getRetrofitService(this@ReportePdfActivity)
                val respuesta = api.obtenerReportePdf("Token $token", calculoId, tipo.ruta)
                if (!respuesta.isSuccessful) {
                    respuesta.errorBody()?.close()
                    throw ErrorHttp(respuesta.code())
                }
                val cuerpo = respuesta.body() ?: throw PdfInvalido()
                // A temporary file in app-private cache, never a public download.
                cuerpo.use { body ->
                    val destino = File.createTempFile("sb-reporte-", ".pdf", cacheDir)
                    temporal = destino
                    withContext(Dispatchers.IO) {
                        copiarPdf(body, destino)
                    }
                }
                val destino = temporal ?: throw PdfInvalido()
                val primera = withContext(Dispatchers.IO) { renderizar(destino, 0) }
                archivo = destino
                temporal = null
                listo = true
                aplicarPagina(0, primera)
                cambiarCarga(false, "")
                if (iniciarGuardado) {
                    iniciarGuardado = false
                    elegirDestino()
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: ErrorHttp) {
                if (e.codigo == 401) {
                    volverLogin()
                } else {
                    mostrarError(
                        when (e.codigo) {
                            403 -> "Tu cuenta no tiene permiso para descargar este reporte."
                            404 -> "Reporte no disponible. El cálculo puede no estar accesible o el servidor aún no incluye este servicio."
                            429 -> "Demasiadas solicitudes. Espera un momento e inténtalo de nuevo."
                            else -> "No se pudo obtener el reporte (HTTP ${e.codigo})."
                        },
                        e.codigo != 403
                    )
                }
            } catch (e: PdfDemasiadoGrande) {
                mostrarError("El PDF supera el límite de 25 MB del visor móvil.", false)
            } catch (e: PdfInvalido) {
                mostrarError("El servidor no devolvió un PDF válido.")
            } catch (e: IOException) {
                mostrarError("No se pudo descargar o leer el PDF. Comprueba el servidor y la conexión.")
            } catch (e: Exception) {
                mostrarError("No se pudo abrir el documento.")
            } finally {
                temporal?.delete()
                if (!isFinishing && !isDestroyed && ocupado) cambiarCarga(false, null)
            }
        }
    }

    private suspend fun copiarPdf(body: ResponseBody, destino: File) {
        val mime = body.contentType()
            ?.toString()
            ?.substringBefore(';')
            ?.trim()

        if (mime == null || !mime.equals("application/pdf", ignoreCase = true)) {
            throw PdfInvalido()
        }
        if (body.contentLength() > MAX_BYTES) throw PdfDemasiadoGrande()
        body.byteStream().use { entrada ->
            // The header guards against an HTML/JSON error masquerading as a PDF.
            val cabecera = ByteArray(5)
            var leidos = 0
            while (leidos < cabecera.size) {
                kotlinx.coroutines.currentCoroutineContext().ensureActive()
                val n = entrada.read(cabecera, leidos, cabecera.size - leidos)
                if (n < 0) throw PdfInvalido()
                leidos += n
            }
            if (!cabecera.contentEquals("%PDF-".toByteArray(Charsets.US_ASCII))) throw PdfInvalido()
            destino.outputStream().buffered().use { salida ->
                salida.write(cabecera)
                copiar(entrada, salida, cabecera.size.toLong())
            }
        }
    }

    private suspend fun copiar(entrada: InputStream, salida: OutputStream, inicial: Long = 0L) {
        val buffer = ByteArray(32 * 1024)
        var total = inicial
        while (true) {
            kotlinx.coroutines.currentCoroutineContext().ensureActive()
            val n = entrada.read(buffer)
            if (n < 0) break
            total += n
            if (total > MAX_BYTES) throw PdfDemasiadoGrande()
            salida.write(buffer, 0, n)
        }
    }

    /** Open only one page at a time, capped to a bounded bitmap size. */
    private fun renderizar(file: File, indice: Int): Pagina {
        val descriptor = ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY)
        val renderer = try {
            PdfRenderer(descriptor)
        } catch (e: Exception) {
            descriptor.close()
            throw e
        }
        renderer.use { pdf ->
            if (pdf.pageCount <= 0 || indice !in 0 until pdf.pageCount) throw PdfInvalido()
            pdf.openPage(indice).use { page ->
                val escala = minOf(3f, 2200f / maxOf(page.width, page.height).coerceAtLeast(1))
                val ancho = (page.width * escala).roundToInt().coerceAtLeast(1)
                val alto = (page.height * escala).roundToInt().coerceAtLeast(1)
                val bitmap = Bitmap.createBitmap(ancho, alto, Bitmap.Config.ARGB_8888)
                try {
                    bitmap.eraseColor(Color.WHITE)
                    page.render(bitmap, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY)
                    return Pagina(bitmap, pdf.pageCount)
                } catch (e: Exception) {
                    bitmap.recycle()
                    throw e
                }
            }
        }
    }

    private fun mostrarPagina(indice: Int) {
        val destino = archivo ?: return
        if (!listo || ocupado || indice !in 0 until totalPaginas) return
        cambiarCarga(true, "Abriendo página…")
        lifecycleScope.launch {
            try {
                val nueva = withContext(Dispatchers.IO) { renderizar(destino, indice) }
                aplicarPagina(indice, nueva)
                cambiarCarga(false, "")
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                cambiarCarga(false, "No se pudo mostrar esa página.")
            }
        }
    }

    private fun aplicarPagina(indice: Int, nueva: Pagina) {
        pagina = indice
        totalPaginas = nueva.total
        imagen.setImageBitmap(nueva.bitmap)
        imagen.contentDescription = "Página ${pagina + 1} de $totalPaginas"
        imagen.visibility = View.VISIBLE
        pie.text = "${pagina + 1} / $totalPaginas"
        acciones.visibility = View.VISIBLE
    }

    private fun elegirDestino() {
        if (ocupado || !listo || seleccionandoDestino || archivo == null) return
        seleccionandoDestino = true
        actualizarAcciones()
        try {
            selectorDestino.launch(tipo.nombreArchivo(calculoId))
        } catch (e: Exception) {
            seleccionandoDestino = false
            cambiarCarga(false, "No hay un selector de archivos disponible.")
        }
    }

    private fun guardarEn(uri: Uri) {
        val origen = archivo
        if (!listo || ocupado || origen == null || !origen.isFile) {
            // A document picker result can arrive while an Activity is being
            // recreated. Do not change the in-flight loading state.
            Toast.makeText(this, "Cuando el reporte esté listo, vuelve a elegir Guardar PDF.", Toast.LENGTH_LONG).show()
            actualizarAcciones()
            return
        }
        if (Sesion.token.isNullOrBlank()) {
            volverLogin()
            return
        }
        cambiarCarga(true, "Guardando PDF…")
        lifecycleScope.launch {
            try {
                withContext(Dispatchers.IO) {
                    val salida = contentResolver.openOutputStream(uri, "w")
                        ?: throw IOException("No se pudo abrir el destino")
                    salida.use { output -> origen.inputStream().use { copiar(it, output) } }
                }
                cambiarCarga(false, "PDF guardado correctamente.")
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                cambiarCarga(false, "No se pudo guardar el PDF completo. Revisa el archivo de destino e inténtalo nuevamente.")
            }
        }
    }

    private fun mostrarError(mensaje: String, reintento: Boolean = true) {
        if (isFinishing || isDestroyed) return
        listo = false
        imagen.visibility = View.GONE
        acciones.visibility = View.GONE
        reintentar.visibility = if (reintento) View.VISIBLE else View.GONE
        cambiarCarga(false, mensaje)
    }

    private fun cambiarCarga(carga: Boolean, mensaje: String?) {
        if (isFinishing || isDestroyed) return
        ocupado = carga
        progreso.visibility = if (carga) View.VISIBLE else View.GONE
        if (mensaje != null) {
            estado.text = mensaje
            estado.visibility = if (mensaje.isEmpty()) View.GONE else View.VISIBLE
        }
        actualizarAcciones()
    }

    private fun actualizarAcciones() {
        if (!::guardar.isInitialized) return
        val disponible = listo && !ocupado && !seleccionandoDestino
        guardar.isEnabled = disponible
        anterior.isEnabled = disponible && pagina > 0
        siguiente.isEnabled = disponible && pagina + 1 < totalPaginas
        reintentar.isEnabled = !ocupado
    }

    private fun volverLogin() {
        Sesion.limpiar()
        startActivity(Intent(this, MainPrincipal::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK
        })
        finish()
    }

    override fun onDestroy() {
        archivo?.delete()
        archivo = null
        super.onDestroy()
    }
}
