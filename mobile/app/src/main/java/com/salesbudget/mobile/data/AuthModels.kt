package com.salesbudget.mobile.data

data class LoginRequest(
    val username: String,
    val password: String
)

data class Usuario(
    val id: Int,
    val username: String,
    val roles: List<String>
)

data class LoginResponse(
    val exito: Boolean,
    val codigo: String?,
    val mensaje: String?,
    val token: String?,
    val expira: String?,
    val usuario: Usuario?
)