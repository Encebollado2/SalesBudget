package com.salesbudget.mobile.data

import com.google.gson.annotations.SerializedName

data class RespuestaDatos<T>(
    val exito: Boolean,
    val datos: T?
)

data class RespuestaSimple(
    val exito: Boolean,
    val mensaje: String?
)

data class Empresa(
    val id: Int,
    val nombre: String,

    @SerializedName("unidad_medida")
    val unidadMedida: String,

    val moneda: String
)

data class Escenario(
    val id: Int,

    @SerializedName("empresa_id")
    val empresaId: Int,

    val nombre: String,

    @SerializedName("tipo_periodo")
    val tipoPeriodo: String,

    val horizonte: Int,

    @SerializedName("revision_entradas")
    val revisionEntradas: Int
)

data class CalculoGuardado(
    val id: Int,

    @SerializedName("escenario_id")
    val escenarioId: Int,

    val fecha: String,
    val vigente: Boolean,

    @SerializedName("total_proyectado")
    val totalProyectado: Long
)

data class ResumenCalculo(

    @SerializedName("calculo_id")
    val calculoId: Int,

    val vigente: Boolean,
    val moneda: String,

    @SerializedName("unidad_medida")
    val unidadMedida: String,

    @SerializedName("total_unidades")
    val totalUnidades: Long,

    @SerializedName("total_ventas_brutas")
    val totalVentasBrutas: String,

    val periodos: List<PeriodoResumen>,
    val lineas: List<LineaResumen>
)

data class PeriodoResumen(

    @SerializedName("periodo_inicio")
    val periodoInicio: String,

    val unidades: Long,

    @SerializedName("ventas_brutas")
    val ventasBrutas: String
)

data class LineaResumen(
    val nombre: String,
    val unidades: Long,

    @SerializedName("ventas_brutas")
    val ventasBrutas: String
)