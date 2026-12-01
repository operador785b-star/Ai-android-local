package com.ialocal.android.inference

import java.io.File
import java.util.Base64

// Sustitutos de los dos tipos que este ensayo no necesita cargar desde Android.
data class Exchange(val user: String, val assistant: String)
internal object NativeBridge {
    fun inspectModel(path: String): Int = error("El ensayo solo formatea mensajes: $path")
}

fun main() {
    for (history in listOf(emptyList(), listOf(Exchange("Hola", "¿En qué te ayudo?")))) {
        val rendered = EngineProfile.NANBEIGE.prompts(history, "Prueba de plantilla").first()
        println(Base64.getEncoder().encodeToString(rendered))
    }
}
