package com.salesbudget.mobile.services

import android.content.Context
import android.content.pm.ApplicationInfo
import com.salesbudget.mobile.data.*
import retrofit2.Response
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.*

interface RetrofitService {

    // REPORTES PDF (contrato del Sprint 3)
    @Streaming
    @GET("calculos/{calculoId}/reportes/{tipo}/")
    suspend fun obtenerReportePdf(
        @Header("Authorization") token: String,
        @Path("calculoId") calculoId: Int,
        @Path("tipo") tipo: String
    ): Response<okhttp3.ResponseBody>


    // AUTENTICACION

    @POST("auth/login/")
    suspend fun login(
        @Body datos: LoginRequest
    ): Response<LoginResponse>

    @POST("auth/logout/")
    suspend fun logout(
        @Header("Authorization") token: String
    ): Response<RespuestaSimple>

    // EMPRESAS

    @GET("empresas/")
    suspend fun obtenerEmpresas(
        @Header("Authorization") token: String
    ): Response<RespuestaDatos<List<Empresa>>>

    // ESCENARIOS

    @GET("empresas/{empresaId}/escenarios/")
    suspend fun obtenerEscenarios(
        @Header("Authorization") token: String,
        @Path("empresaId") empresaId: Int
    ): Response<RespuestaDatos<List<Escenario>>>

    // CALCULOS GUARDADOS

    @GET("escenarios/{escenarioId}/calculos/")
    suspend fun obtenerCalculos(
        @Header("Authorization") token: String,
        @Path("escenarioId") escenarioId: Int
    ): Response<RespuestaDatos<List<CalculoGuardado>>>

    // RESUMEN GERENCIAL

    @GET("calculos/{calculoId}/resumen/")
    suspend fun obtenerResumen(
        @Header("Authorization") token: String,
        @Path("calculoId") calculoId: Int
    ): Response<RespuestaDatos<ResumenCalculo>>
}

object RetrofitInstance {

    private const val BASE_URL =
        "http://127.0.0.1:8000/api/"

    private val retrofit by lazy {
        Retrofit.Builder()
            .baseUrl(BASE_URL)
            .addConverterFactory(
                GsonConverterFactory.create()
            )
            .build()
    }

    fun getRetrofitService(
        context: Context
    ): RetrofitService {

        check(
            (context.applicationInfo.flags and
                    ApplicationInfo.FLAG_DEBUGGABLE) != 0
        ) {
            "El servidor local solo está disponible en desarrollo."
        }

        return retrofit.create(RetrofitService::class.java)
    }
}