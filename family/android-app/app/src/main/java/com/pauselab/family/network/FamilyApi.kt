package com.pauselab.family.network

import com.pauselab.family.data.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.IOException
import java.util.concurrent.TimeUnit

object FamilyApi {
    @Volatile var BASE_URL: String = "http://10.0.2.2:8000/"
    @Volatile var TOKEN: String? = null

    private val JSON = Json { ignoreUnknownKeys = true; encodeDefaults = true }
    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(60, TimeUnit.SECONDS)
        .build()
    private val JSON_MEDIA = "application/json; charset=utf-8".toMediaType()

    suspend fun login(uid: String, pwd: String): LoginData? = withContext(Dispatchers.IO) {
        try {
            val req = Request.Builder()
                .url(BASE_URL + "api/v1/users/login")
                .post(kotlinx.serialization.json.Json.encodeToString(LoginRequest(uid, pwd)).toRequestBody(JSON_MEDIA))
                .build()
            client.newCall(req).execute().use { resp ->
                val text = resp.body?.string().orEmpty()
                if (!resp.isSuccessful) return@withContext null
                val env = JSON.parseToString(text).let { s ->
                    JSON.decodeFromString(ApiEnvelope.serializer(LoginData.serializer()), s)
                }
                env.data
            }
        } catch (e: IOException) { null }
    }

    suspend fun postFeedback(recordId: String, decision: String, comment: String, familyUserId: String): Boolean = withContext(Dispatchers.IO) {
        try {
            val req = Request.Builder()
                .url(BASE_URL + "api/v1/feedback")
                .post(JSON.encodeToString(FeedbackRequest(recordId, decision, comment, familyUserId)).toRequestBody(JSON_MEDIA))
                .apply { TOKEN?.let { addHeader("Authorization", "Bearer $it") } }
                .build()
            client.newCall(req).execute().use { it.isSuccessful }
        } catch (_: Throwable) { false }
    }
}
