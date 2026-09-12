package com.pauselab.elder.viewmodel

import android.app.Application
import android.net.Uri
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.pauselab.elder.data.*
import com.pauselab.elder.network.ApiClient
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileOutputStream
import java.util.Locale

data class UiState(
    val token: String = "",
    val userId: String = "",
    val nickname: String = "老人用户",
    val baseUrl: String = "http://10.0.2.2:8000/",
    val fontScale: Float = 1f,
    val theme: String = "system",
    val history: List<DetectionRecord> = emptyList(),
    val pendingMessages: List<PendingMessage> = emptyList(),
    val familyBindings: List<FamilyBinding> = emptyList(),
    val currentDetection: DetectResult? = null,
    val isLoading: Boolean = false,
    val errorMessage: String? = null,
)

class MainViewModel(private val app: Application) : AndroidViewModel(app) {

    private val _state = MutableStateFlow(UiState())
    val state: StateFlow<UiState> = _state.asStateFlow()

    private var tts: TextToSpeech? = null

    init {
        viewModelScope.launch {
            // 加载 prefs
            Prefs.load(app)
            val token = ApiClient.TOKEN ?: ""
            val uid = Prefs.getUserId(app)
            val nick = Prefs.getNickname(app)
            val baseUrl = Prefs.getBaseUrl(app)
            val fs = Prefs.getFontScale(app)
            val theme = Prefs.getTheme(app)
            _state.update { it.copy(token = token, userId = uid, nickname = nick, baseUrl = baseUrl, fontScale = fs, theme = theme) }

            tts = TextToSpeech(app) { status ->
                if (status == TextToSpeech.SUCCESS) {
                    tts?.language = Locale.SIMPLIFIED_CHINESE
                }
            }

            if (token.isNotBlank()) refreshAll()
        }
    }

    fun setBaseUrl(url: String) {
        viewModelScope.launch {
            Prefs.setBaseUrl(app, url)
            _state.update { it.copy(baseUrl = url) }
        }
    }

    fun setFontScale(scale: Float) {
        viewModelScope.launch {
            Prefs.setFontScale(app, scale)
            _state.update { it.copy(fontScale = scale) }
        }
    }

    fun setTheme(theme: String) {
        viewModelScope.launch {
            Prefs.setTheme(app, theme)
            _state.update { it.copy(theme = theme) }
        }
    }

    suspend fun login(uid: String, pwd: String): Result<LoginData> = withContext(Dispatchers.IO) {
        try {
            val r = ApiClient.login(uid, pwd)
            Prefs.saveAuth(app, r.token, r.user.user_id, r.user.nickname)
            _state.update { it.copy(token = r.token, userId = r.user.user_id, nickname = r.user.nickname) }
            Result.success(r)
        } catch (e: Throwable) { Result.failure(e) }
    }

    suspend fun register(uid: String, pwd: String, nickname: String): Result<User> = withContext(Dispatchers.IO) {
        try {
            val r = ApiClient.register(uid, pwd, nickname)
            Prefs.saveAuth(app, "", uid, nickname)  // 注册后要求重新登录
            _state.update { it.copy(nickname = nickname, userId = uid) }
            Result.success(r)
        } catch (e: Throwable) { Result.failure(e) }
    }

    fun logout() {
        viewModelScope.launch {
            Prefs.clearAuth(app)
            _state.update { UiState(baseUrl = it.baseUrl, fontScale = it.fontScale, theme = it.theme) }
        }
    }

    fun updateNickname(nickname: String): Result<User> {
        val r = kotlinx.coroutines.runBlocking { runCatching { ApiClient.updateNickname(nickname) } }
        return if (r.isSuccess) {
            viewModelScope.launch { Prefs.setNickname(app, nickname) }
            _state.update { it.copy(nickname = nickname) }
            Result.success(r.getOrThrow())
        } else Result.failure(r.exceptionOrNull()!!)
    }

    suspend fun changePassword(oldPwd: String, newPwd: String): Result<Unit> = withContext(Dispatchers.IO) {
        try { Result.success(ApiClient.changePassword(oldPwd, newPwd)) }
        catch (e: Throwable) { Result.failure(e) }
    }

    fun refreshAll() {
        viewModelScope.launch {
            _state.update { it.copy(isLoading = true) }
            try {
                val me = ApiClient.me()
                val hist = ApiClient.history()
                val pending = ApiClient.pendingMessages()
                val fams = ApiClient.listFamily()
                _state.update {
                    it.copy(
                        nickname = me.nickname,
                        history = hist,
                        pendingMessages = pending,
                        familyBindings = fams,
                        isLoading = false,
                    )
                }
            } catch (e: Throwable) {
                _state.update { it.copy(isLoading = false, errorMessage = e.message) }
            }
        }
    }

    fun loadFamily() {
        viewModelScope.launch {
            try { _state.update { it.copy(familyBindings = ApiClient.listFamily()) } }
            catch (e: Throwable) { _state.update { it.copy(errorMessage = e.message) } }
        }
    }

    fun bindFamily(familyUid: String, nickname: String) {
        viewModelScope.launch {
            try { ApiClient.bindFamily(familyUid, nickname); loadFamily() }
            catch (e: Throwable) { _state.update { it.copy(errorMessage = e.message) } }
        }
    }

    fun unbindFamily(bindingId: String) {
        viewModelScope.launch {
            try { ApiClient.unbindFamily(bindingId); loadFamily() }
            catch (e: Throwable) { _state.update { it.copy(errorMessage = e.message) } }
        }
    }

    fun detectFile(uri: Uri, ctx: android.content.Context) {
        viewModelScope.launch {
            _state.update { it.copy(isLoading = true, errorMessage = null, currentDetection = null) }
            try {
                val tmp = File.createTempFile("detect_", ".tmp", ctx.cacheDir)
                ctx.contentResolver.openInputStream(uri)?.use { ins ->
                    FileOutputStream(tmp).use { out -> ins.copyTo(out) }
                }
                val mime = ctx.contentResolver.getType(uri) ?: "image/*"
                val kind = when {
                    mime.startsWith("image/") -> "image"
                    mime.startsWith("audio/") -> "audio"
                    mime.startsWith("video/") -> "video"
                    else -> "image"
                }
                val r = ApiClient.detect(tmp, kind)
                _state.update { it.copy(currentDetection = r, isLoading = false) }
                refreshAll()
            } catch (e: Throwable) {
                _state.update { it.copy(isLoading = false, errorMessage = e.message) }
            }
        }
    }

    fun clearError() { _state.update { it.copy(errorMessage = null) } }
    fun clearCurrentDetection() { _state.update { it.copy(currentDetection = null) } }

    fun popMessages() {
        viewModelScope.launch {
            try {
                ApiClient.popMessages()
                _state.update { it.copy(pendingMessages = emptyList()) }
            } catch (_: Throwable) {}
        }
    }

    fun speak(text: String) {
        if (text.isBlank()) return
        tts?.speak(text, TextToSpeech.QUEUE_FLUSH, null, "elder-${System.currentTimeMillis()}")
    }

    fun stopTts() { tts?.stop() }

    override fun onCleared() {
        tts?.stop(); tts?.shutdown()
    }
}
