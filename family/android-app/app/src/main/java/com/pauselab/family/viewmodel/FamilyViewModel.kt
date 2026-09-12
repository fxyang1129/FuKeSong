package com.pauselab.family.viewmodel

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.pauselab.family.data.Prefs
import com.pauselab.family.network.FamilyApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class FamilyUiState(
    val token: String = "",
    val userId: String = "",
    val nickname: String = "家人用户",
    val baseUrl: String = "http://10.0.2.2:8000/",
    val fontScale: Float = 1f,
    val theme: String = "system",
    val error: String? = null,
)

class FamilyViewModel(private val app: Application) : AndroidViewModel(app) {
    private val _state = MutableStateFlow(FamilyUiState())
    val state: StateFlow<FamilyUiState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            Prefs.load(app)
            _state.update { it.copy(
                token = FamilyApi.TOKEN.orEmpty(),
                baseUrl = FamilyApi.BASE_URL,
                fontScale = Prefs.getFontScale(app),
                theme = Prefs.getTheme(app),
            ) }
        }
    }

    fun logout() {
        viewModelScope.launch {
            Prefs.clearAuth(app)
            _state.update { FamilyUiState(baseUrl = it.baseUrl, fontScale = it.fontScale, theme = it.theme) }
        }
    }
}
