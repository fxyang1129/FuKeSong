package com.pauselab.elder.network

import com.pauselab.elder.data.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import okhttp3.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.File
import java.io.IOException
import java.util.concurrent.TimeUnit

/**
 * 简单封装的 HTTP 客户端(用 OkHttp + kotlinx.serialization)。
 *
 * baseUrl 默认 "http://10.0.2.2:8000/" (Android 模拟器访问宿主机) ;
 * 真机调试改 buildConfig.API_BASE 或运行时设 BASE_URL。
 */
object ApiClient {
    @Volatile var BASE_URL: String = "http://10.0.2.2:8000/"

    @Volatile var TOKEN: String? = null

    private val JSON = Json { ignoreUnknownKeys = true; encodeDefaults = true }

    private val client: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(120, TimeUnit.SECONDS)
        .writeTimeout(120, TimeUnit.SECONDS)
        .build()

    private val JSON_MEDIA = "application/json; charset=utf-8".toMediaType()

    private fun envelope(json: String): ApiEnvelope<kotlinx.serialization.json.JsonElement> {
        return JSON.parseToJsonElement(json).let { el ->
            JSON.decodeFromJsonElement(ApiEnvelope.serializer(kotlinx.serialization.json.JsonElement.serializer()), el)
        }
    }

    private suspend inline fun <reified T> request(
        method: String,
        path: String,
        body: String? = null,
    ): T = withContext(Dispatchers.IO) {
        val req = Request.Builder()
            .url(BASE_URL + path.removePrefix("/"))
            .method(method, body?.toRequestBody(JSON_MEDIA))
            .apply { TOKEN?.let { addHeader("Authorization", "Bearer $it") } }
            .build()
        client.newCall(req).execute().use { resp ->
            val text = resp.body?.string().orEmpty()
            if (!resp.isSuccessful) throw IOException("HTTP ${resp.code}: $text")
            val env = JSON.parseToJsonElement(text)
            val typed = JSON.decodeFromJsonElement(
                ApiEnvelope.serializer(T::class.serializer()), env
            )
            val d = typed.data ?: throw IOException("空响应: $text")
            d
        }
    }

    private suspend inline fun <reified T> requestJson(
        method: String,
        path: String,
        jsonBody: String,
    ): T = request(method, path, jsonBody)

    // ---- 公开 API ----
    suspend fun login(uid: String, pwd: String): LoginData =
        requestJson("POST", "/api/v1/users/login",
            JSON.encodeToString(LoginRequest(uid, pwd)))

    suspend fun register(uid: String, pwd: String, nickname: String = "老人用户"): User =
        requestJson("POST", "/api/v1/users/register",
            JSON.encodeToString(RegisterRequest(uid, pwd, nickname)))

    suspend fun me(): User = request("GET", "/api/v1/users/me")

    suspend fun updateNickname(nickname: String): User =
        requestJson("PATCH", "/api/v1/users/me",
            JSON.encodeToString(ChangeNicknameRequest(nickname)))

    suspend fun changePassword(oldPwd: String, newPwd: String) {
        request<kotlinx.serialization.json.JsonElement>("POST", "/api/v1/users/me/password",
            JSON.encodeToString(ChangePasswordRequest(oldPwd, newPwd)))
    }

    suspend fun listFamily(): List<FamilyBinding> {
        data class R(val bindings: List<FamilyBinding> = emptyList())
        val r: R = request("GET", "/api/v1/users/me/family")
        return r.bindings
    }

    suspend fun bindFamily(familyUid: String, nickname: String): FamilyBinding =
        requestJson("POST", "/api/v1/users/me/family",
            JSON.encodeToString(BindFamilyRequest(familyUid, nickname)))

    suspend fun unbindFamily(bindingId: String) {
        request<kotlinx.serialization.json.JsonElement>("DELETE", "/api/v1/users/me/family/$bindingId")
    }

    suspend fun detect(file: File, mediaKind: String): DetectResult = withContext(Dispatchers.IO) {
        val req = Request.Builder()
            .url(BASE_URL + "api/v1/detect")
            .post(
                MultipartBody.Builder()
                    .setType(MultipartBody.FORM)
                    .addFormDataPart("file", file.name, file.asRequestBody("image/*".toMediaType()))
                    .build()
            )
            .apply { TOKEN?.let { addHeader("Authorization", "Bearer $it") } }
            .build()
        client.newCall(req).execute().use { resp ->
            val text = resp.body?.string().orEmpty()
            if (!resp.isSuccessful) throw IOException("HTTP ${resp.code}: $text")
            JSON.decodeFromString<ApiEnvelope<DetectResult>>(text).data
                ?: throw IOException("空响应: $text")
        }
    }

    suspend fun history(query: String = ""): List<DetectionRecord> {
        data class R(val records: List<DetectionRecord> = emptyList())
        val r: R = if (query.isBlank()) request("GET", "/api/v1/history")
                  else request("GET", "/api/v1/history?q=${java.net.URLEncoder.encode(query, "UTF-8")}")
        return r.records
    }

    suspend fun record(id: String): DetectionRecord =
        request("GET", "/api/v1/history/$id")

    suspend fun pendingMessages(): List<PendingMessage> {
        data class R(val messages: List<PendingMessage> = emptyList())
        val r: R = request("GET", "/api/v1/messages")
        return r.messages
    }

    suspend fun popMessages(): List<PendingMessage> {
        data class R(val messages: List<PendingMessage> = emptyList())
        val r: R = request("POST", "/api/v1/messages/pop")
        return r.messages
    }
}
