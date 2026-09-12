package com.pauselab.elder

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.animation.*
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Surface
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.lifecycle.ViewModelProvider
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.pauselab.elder.ui.nav.Routes
import com.pauselab.elder.ui.screens.*
import com.pauselab.elder.ui.theme.LocalFontScale
import com.pauselab.elder.ui.theme.PauseLabTheme
import com.pauselab.elder.ui.theme.ThemeMode
import com.pauselab.elder.viewmodel.MainViewModel

class MainActivity : ComponentActivity() {

    private val vm: MainViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            PauseLabTheme(themeMode = ThemeMode.System, fontScale = vm.state.collectAsState().value.fontScale) {
                Surface(modifier = Modifier.fillMaxSize(), color = androidx.compose.material3.MaterialTheme.colorScheme.background) {
                    AppRoot(vm)
                }
            }
        }
    }
}

@Composable
fun AppRoot(vm: MainViewModel) {
    val nav = rememberNavController()
    val s by vm.state.collectAsState()
    // 字体缩放
    val density = LocalDensity.current
    val scale = s.fontScale
    androidx.compose.runtime.CompositionLocalProvider(
        LocalDensity provides androidx.compose.ui.unit.Density(density.density, fontScale = density.fontScale * scale)
    ) {
        NavHost(
            navController = nav,
            startDestination = if (s.token.isBlank()) Routes.LOGIN else Routes.HOME,
            enterTransition = { fadeIn() + slideInHorizontally(initialOffsetX = { it / 4 }) },
            exitTransition = { fadeOut() },
            popEnterTransition = { fadeIn() + slideInHorizontally(initialOffsetX = { -it / 4 }) },
            popExitTransition = { fadeOut() + slideOutHorizontally(targetOffsetX = { it / 4 }) },
        ) {
            composable(Routes.LOGIN) {
                LoginScreen(vm,
                    onLogged = {
                        nav.navigate(Routes.HOME) { popUpTo(Routes.LOGIN) { inclusive = true } }
                    },
                    onGoRegister = { nav.navigate(Routes.REGISTER) }
                )
            }
            composable(Routes.REGISTER) {
                RegisterScreen(vm,
                    onBack = { nav.popBackStack() },
                    onRegistered = {
                        // 注册成功回登录
                        nav.popBackStack()
                    }
                )
            }
            composable(Routes.HOME) {
                HomeScreen(
                    vm,
                    onGoDetection = { nav.navigate(Routes.DETECTION) },
                    onGoList = { nav.navigate(Routes.LIST) },
                    onOpenMessage = { msg ->
                        vm.popMessages()
                        nav.navigate(Routes.detail(msg.record_id))
                    }
                )
            }
            composable(Routes.LIST) {
                ListScreen(vm,
                    onOpenDetail = { rec -> nav.navigate(Routes.detail(rec.record_id)) }
                )
            }
            composable(Routes.ME) {
                MeScreen(
                    vm,
                    onSettings = { nav.navigate(Routes.SETTINGS) },
                    onFamily = { nav.navigate(Routes.FAMILY) },
                    onNewbie = { nav.navigate(Routes.NEWBIE) },
                    onLogout = {
                        vm.logout()
                        nav.navigate(Routes.LOGIN) { popUpTo(Routes.HOME) { inclusive = true } }
                    }
                )
            }
            composable(Routes.DETECTION) {
                DetectionScreen(vm,
                    onBack = { nav.popBackStack() },
                    onRead = {}
                )
            }
            composable(Routes.DETAIL) { entry ->
                val id = entry.arguments?.getString("recordId") ?: ""
                DetailScreen(vm, id, onBack = { nav.popBackStack() })
            }
            composable(Routes.FAMILY) {
                FamilyBindingScreen(vm, onBack = { nav.popBackStack() })
            }
            composable(Routes.SETTINGS) {
                SettingsScreen(vm, onBack = { nav.popBackStack() })
            }
            composable(Routes.NEWBIE) {
                NewbieGuideScreen(
                    onBack = { nav.popBackStack() },
                    onGoHome = {
                        nav.navigate(Routes.HOME) { popUpTo(Routes.ME) { inclusive = false } }
                    }
                )
            }
        }
    }
}
