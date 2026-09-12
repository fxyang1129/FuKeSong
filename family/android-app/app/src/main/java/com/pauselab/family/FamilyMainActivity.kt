package com.pauselab.family

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.animation.*
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.pauselab.family.ui.screens.*
import com.pauselab.family.ui.theme.FamilyTheme
import com.pauselab.family.viewmodel.FamilyViewModel

class FamilyMainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            FamilyTheme {
                Surface(modifier = Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
                    AppRoot()
                }
            }
        }
    }
}

@Composable
fun AppRoot() {
    val nav = rememberNavController()
    val vm: FamilyViewModel = viewModel()
    val s by vm.state.collectAsState()
    val density = LocalDensity.current

    androidx.compose.runtime.CompositionLocalProvider(
        LocalDensity provides androidx.compose.ui.unit.Density(density.density, fontScale = density.fontScale * s.fontScale)
    ) {
        NavHost(
            navController = nav,
            startDestination = if (s.token.isBlank()) "login" else "home",
            enterTransition = { fadeIn() + slideInHorizontally(initialOffsetX = { it / 4 }) },
            exitTransition = { fadeOut() },
            popEnterTransition = { fadeIn() + slideInHorizontally(initialOffsetX = { -it / 4 }) },
            popExitTransition = { fadeOut() + slideOutHorizontally(targetOffsetX = { it / 4 }) },
        ) {
            composable("login") {
                LoginScreen(onLogged = {
                    nav.navigate("home") { popUpTo("login") { inclusive = true } }
                })
            }
            composable("home") {
                HomeScreen(
                    onOpenRecord = { /* TODO: detail */ },
                    onSettings = { nav.navigate("settings") }
                )
            }
            composable("settings") {
                SettingsScreen(
                    onBack = { nav.popBackStack() },
                    onLogout = {
                        vm.logout()
                        nav.navigate("login") { popUpTo("home") { inclusive = true } }
                    }
                )
            }
        }
    }
}
