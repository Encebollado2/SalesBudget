package com.salesbudget.mobile.services

import com.salesbudget.mobile.data.Usuario

object Sesion {

    var token: String? = null
        private set

    var usuario: Usuario? = null
        private set

    var expira: String? = null
        private set

    fun iniciar(
        nuevoToken: String,
        nuevoUsuario: Usuario,
        fechaExpiracion: String?
    ) {
        token = nuevoToken
        usuario = nuevoUsuario
        expira = fechaExpiracion
    }

    fun limpiar() {
        token = null
        usuario = null
        expira = null
    }
}