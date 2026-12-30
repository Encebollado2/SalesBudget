package com.salesbudget.mobile.main

import com.google.android.material.dialog.MaterialAlertDialogBuilder
import android.os.Bundle
import android.view.View
import android.view.inputmethod.EditorInfo
import android.widget.ProgressBar
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.lifecycle.lifecycleScope
import com.google.android.material.button.MaterialButton
import com.google.android.material.textfield.TextInputEditText
import com.google.android.material.textfield.TextInputLayout
import com.google.gson.JsonParseException
import com.salesbudget.mobile.R
import com.salesbudget.mobile.data.LoginRequest
import com.salesbudget.mobile.services.RetrofitInstance
import com.salesbudget.mobile.services.Sesion
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import java.io.IOException
import android.content.Intent
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen

class MainPrincipal : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {

        val splashScreen = installSplashScreen()

        super.onCreate(savedInstanceState)

        WindowCompat.setDecorFitsSystemWindows(window, false)
        setContentView(R.layout.mainprincipal)

        configurarInsets()

        val contenidoLogin = findViewById<View>(R.id.loginContent)

        splashScreen.setOnExitAnimationListener { splash ->

            if (savedInstanceState == null) {
                contenidoLogin.alpha = 0.55f
                contenidoLogin.translationY = 16f * resources.displayMetrics.density
                contenidoLogin.animate()
                    .alpha(1f)
                    .translationY(0f)
                    .setDuration(380L)
                    .start()
            }

            splash.view.animate()
                .scaleX(1.08f)
                .scaleY(1.08f)
                .alpha(0f)
                .setDuration(320L)
                .withEndAction { splash.remove() }
                .start()
        }

        val txtUsuario =
            findViewById<TextInputEditText>(R.id.txtUsuario)

        val txtContrasena =
            findViewById<TextInputEditText>(R.id.txtContrasena)

        val layoutUsuario =
            findViewById<TextInputLayout>(R.id.layoutUsuario)

        val layoutContrasena =
            findViewById<TextInputLayout>(R.id.layoutContrasena)

        val btnLogin =
            findViewById<MaterialButton>(R.id.btnLogin)

        val progressLogin =
            findViewById<ProgressBar>(R.id.progressLogin)

        txtContrasena.isSaveEnabled = false

        btnLogin.isEnabled = true
        val iconoLogin = btnLogin.icon

        txtContrasena.setOnEditorActionListener { _, actionId, _ ->
            if (actionId == EditorInfo.IME_ACTION_DONE && btnLogin.isEnabled) {
                btnLogin.performClick()
                true
            } else {
                false
            }
        }

        btnLogin.setOnClickListener {

            val usuario =
                txtUsuario.text.toString().trim()

            val contrasena =
                txtContrasena.text.toString()

            layoutUsuario.error = null
            layoutContrasena.error = null

            if (usuario.isBlank()) {
                layoutUsuario.error = "Ingrese su usuario"
                return@setOnClickListener
            }

            if (contrasena.isEmpty()) {
                layoutContrasena.error = "Ingrese su contraseña"
                return@setOnClickListener
            }

            WindowCompat.getInsetsController(window, btnLogin)
                .hide(WindowInsetsCompat.Type.ime())

            btnLogin.isEnabled = false
            btnLogin.icon = null
            btnLogin.setText(R.string.sb_login_loading)
            layoutUsuario.isEnabled = false
            layoutContrasena.isEnabled = false
            progressLogin.visibility = View.VISIBLE

            Sesion.limpiar()

            lifecycleScope.launch {

                try {

                    val respuesta = RetrofitInstance
                        .getRetrofitService(this@MainPrincipal)
                        .login(
                            LoginRequest(
                                username = usuario,
                                password = contrasena
                            )
                        )

                    val datos = respuesta.body()

                    if (
                        respuesta.isSuccessful &&
                        datos?.exito == true &&
                        !datos.token.isNullOrBlank() &&
                        datos.usuario != null
                    ) {

                        Sesion.iniciar(
                            datos.token,
                            datos.usuario,
                            datos.expira
                        )

                        txtContrasena.text?.clear()

                        startActivity(
                            Intent(
                                this@MainPrincipal,
                                DashboardActivity::class.java
                            )
                        )

                        finish()

                    } else {

                        val mensaje = when (respuesta.code()) {
                            400 -> "Revise los datos ingresados."
                            401 -> "Usuario o contraseña incorrectos."
                            403 -> "Acceso no autorizado."
                            429 -> "Demasiados intentos. Espere un momento."
                            500 -> "Error interno del servidor."
                            else -> "No se pudo iniciar sesión."
                        }

                        mostrarError(mensaje)
                    }

                } catch (e: CancellationException) {

                    throw e

                } catch (e: IOException) {

                    mostrarError(
                        "No se pudo conectar con SalesBudget. " +
                                "Verifique que el servidor esté encendido."
                    )

                } catch (e: JsonParseException) {

                    mostrarError("Respuesta del servidor no válida.")

                } catch (e: IllegalStateException) {

                    mostrarError(
                        "La configuración del servidor no está disponible."
                    )

                } finally {

                    if (!isFinishing && !isDestroyed) {
                        btnLogin.setText(R.string.iniciar_sesion)
                        btnLogin.icon = iconoLogin
                        layoutUsuario.isEnabled = true
                        layoutContrasena.isEnabled = true
                        btnLogin.isEnabled = true
                        progressLogin.visibility = View.GONE
                    }
                }
            }
        }
    }

    private fun mostrarError(mensaje: String) {
        if (isFinishing || isDestroyed) return

        MaterialAlertDialogBuilder(this)
            .setTitle("SalesBudget")
            .setMessage(mensaje)
            .setPositiveButton("Aceptar", null)
            .show()
    }

    private fun configurarInsets() {

        val root = findViewById<View>(R.id.mainRoot)

        val left = root.paddingLeft
        val top = root.paddingTop
        val right = root.paddingRight
        val bottom = root.paddingBottom

        ViewCompat.setOnApplyWindowInsetsListener(root) { view, insets ->

            val bars = insets.getInsets(
                WindowInsetsCompat.Type.systemBars() or
                        WindowInsetsCompat.Type.displayCutout() or
                        WindowInsetsCompat.Type.ime()
            )

            view.setPadding(
                left + bars.left,
                top + bars.top,
                right + bars.right,
                bottom + bars.bottom
            )

            insets
        }

        ViewCompat.requestApplyInsets(root)
    }
}
