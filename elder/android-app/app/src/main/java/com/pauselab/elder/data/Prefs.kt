package com.pauselab.elder.data

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.floatPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.pauselab.elder.network.ApiClient
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map

private val Context.dataStore by preferencesDataStore(name = "user_prefs")

object Prefs {
    private val KEY_TOKEN = stringPreferencesKey("token")
    private val KEY_NICKNAME = stringPreferencesKey("nickname")
    private val KEY_USER_ID = stringPreferencesKey("user_id")
    private val KEY_BASE_URL = stringPreferencesKey("base_url")
    private val KEY_FONT_SCALE = floatPreferencesKey("font_scale")
    private val KEY_THEME = stringPreferencesKey("theme") // system/light/dark

    suspend fun load(ctx: Context) {
        val p = ctx.dataStore.data.first()
        ApiClient.TOKEN = p[KEY_TOKEN]
        p[KEY_BASE_URL]?.let { ApiClient.BASE_URL = it }
    }

    suspend fun saveAuth(ctx: Context, token: String, userId: String, nickname: String) {
        ApiClient.TOKEN = token
        ctx.dataStore.edit {
            it[KEY_TOKEN] = token
            it[KEY_USER_ID] = userId
            it[KEY_NICKNAME] = nickname
        }
    }

    suspend fun clearAuth(ctx: Context) {
        ApiClient.TOKEN = null
        ctx.dataStore.edit {
            it.remove(KEY_TOKEN); it.remove(KEY_USER_ID); it.remove(KEY_NICKNAME)
        }
    }

    suspend fun getNickname(ctx: Context): String =
        ctx.dataStore.data.map { it[KEY_NICKNAME] ?: "老人用户" }.first()

    suspend fun getUserId(ctx: Context): String =
        ctx.dataStore.data.map { it[KEY_USER_ID] ?: "" }.first()

    suspend fun setNickname(ctx: Context, nick: String) {
        ctx.dataStore.edit { it[KEY_NICKNAME] = nick }
    }

    suspend fun getBaseUrl(ctx: Context): String =
        ctx.dataStore.data.map { it[KEY_BASE_URL] ?: "http://10.0.2.2:8000/" }.first()

    suspend fun setBaseUrl(ctx: Context, url: String) {
        ApiClient.BASE_URL = url
        ctx.dataStore.edit { it[KEY_BASE_URL] = url }
    }

    suspend fun getFontScale(ctx: Context): Float =
        ctx.dataStore.data.map { it[KEY_FONT_SCALE] ?: 1f }.first()

    suspend fun setFontScale(ctx: Context, scale: Float) {
        ctx.dataStore.edit { it[KEY_FONT_SCALE] = scale.coerceIn(0.8f, 1.5f) }
    }

    suspend fun getTheme(ctx: Context): String =
        ctx.dataStore.data.map { it[KEY_THEME] ?: "system" }.first()

    suspend fun setTheme(ctx: Context, t: String) {
        ctx.dataStore.edit { it[KEY_THEME] = t }
    }
}
