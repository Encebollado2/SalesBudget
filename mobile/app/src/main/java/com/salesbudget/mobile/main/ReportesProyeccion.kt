package com.salesbudget.mobile.main

import android.view.View
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import com.salesbudget.mobile.R
import com.salesbudget.mobile.services.Sesion
import java.util.Locale

internal enum class TipoReporte(val ruta: String, val titulo: String) {
    EJECUTIVO("ejecutivo", "Reporte ejecutivo"),
    EMPRESARIAL("empresarial", "Reporte empresarial");

    fun nombreArchivo(calculo: Int) = "reporte-$ruta-calculo-$calculo.pdf"
}

/** The API, not these UI rules, authorizes each calculation and report. */
internal object ReportesProyeccion {
    fun configurar(activity: AppCompatActivity, calculoId: Int) {
        val panel = activity.findViewById<View>(R.id.sbPanelReportes)
        val usuario = Sesion.usuario
        if (usuario == null || calculoId <= 0) {
            panel.visibility = View.GONE
            return
        }
        val roles = usuario.roles.map { it.trim().lowercase(Locale.ROOT) }.toSet()
        val esAdminGerente = "administrador" in roles || "gerente" in roles
        val esAnalista = "analista" in roles
        // Sprint 2 returns groups, not is_superuser. A group-less account
        // (e.g. a superuser) must be authorized by the report endpoint.
        val sinRolConocido = !esAdminGerente && !esAnalista
        activity.findViewById<View>(R.id.sbReporteEjecutivo).visibility =
            if (esAdminGerente || sinRolConocido) View.VISIBLE else View.GONE
        activity.findViewById<TextView>(R.id.sbReportePermisos).visibility =
            if (sinRolConocido) View.VISIBLE else View.GONE

        fun vincular(id: Int, tipo: TipoReporte, guardar: Boolean) {
            activity.findViewById<View>(id).setOnClickListener {
                ReportePdfActivity.abrir(activity, calculoId, tipo, guardar)
            }
        }
        vincular(R.id.sbVerEjecutivo, TipoReporte.EJECUTIVO, false)
        vincular(R.id.sbGuardarEjecutivo, TipoReporte.EJECUTIVO, true)
        vincular(R.id.sbVerEmpresarial, TipoReporte.EMPRESARIAL, false)
        vincular(R.id.sbGuardarEmpresarial, TipoReporte.EMPRESARIAL, true)
    }
}
