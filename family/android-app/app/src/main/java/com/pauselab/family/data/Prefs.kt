package com.pauselab.family.data

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.floatPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.pauselab.family.network.FamilyApi
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map

private val Context.dataStore by preferencesDataStore(name = "family_prefs")

object Prefs {
    private val KEY_TOKEN = stringPreferencesKey("token")
    private val KEY_USER_ID = stringPreferencesKey("user_id")
    private val KEY_NICKNAME = stringPreferencesKey("nickname")
    private val KEY_BASE_URL = stringPreferencesKey("base_url")
    private val KEY_FONT_SCALE = floatPreferencesKey("font_scale")
    private val KEY_THEME = stringPreferencesKey("theme")

    suspend fun load(ctx: Context) {
        val p = ctx.dataStore.data.first()
        FamilyApi.TOKEN = p[KEY_TOKEN]
        p[KEY_BASE_URL]?.let { FamilyApi.BASE_URL = it }
    }

    suspend fun saveAuth(ctx: Context, token: String, userId: String, nickname: String) {
        FamilyApi.TOKEN = token
        ctx.dataStore.edit {
            it[KEY_TOKEN] = token
            it[KEY_USER_ID] = userId
            it[KEY_NICKNAME] = nickname
        }
    }

    suspend fun clearAuth(ctx: Context) {
        FamilyApi.TOKEN = null
        ctx.dataStore.edit {
            it.remove(KEY_TOKEN); it.remove(KEY_USER_ID); it.remove(KEY_NICKNAME)
        }
    }

    fun getBaseUrl(ctx: Context): String =
        runCatching {
            kotlinx.coroutines.runBlocking { ctx.dataStore.data.map { it[KEY_BASE_URL] ?: "http://10.0.2.2:8000/" }.first() }
        }.getOrDefault("http://10.0.2.2:8000/")

    fun setBaseUrl(ctx: Context, url: String) = kotlinx.coroutines.runBlocking {
        FamilyApi.BASE_URL = url
        ctx.dataStore.edit { it[KEY_BASE_URL] = url }
    }

    fun getFontScale(ctx: Context): Float =
        runCatching {
            kotlinx.coroutines.runBlocking { ctx.dataStore.data.map { it[KEY_FONT_SCALE] ?: 1f }.first() }
        }.getOrDefault(1f)

    fun setFontScale(ctx: Context, scale: Float) = kotlinx.coroutines.runBlocking {
        ctx.dataStore.edit { it[KEY_FONT_SCALE] = scale.coerceIn(0.8f, 1.5f) }
    }

    fun getTheme(ctx: Context): String =
        runCatching {
            kotlinx.coroutines.runBlocking { ctx.dataStore.data.map { it[KEY_THEME] ?: "system" }.first() }
        }.getOrDefault("system")

    fun setTheme(ctx: Context, t: String) = kotlinx.coroutines.runBlocking {
        ctx.dataStore.edit { it[KEY_THEME] = t }
    }
}
