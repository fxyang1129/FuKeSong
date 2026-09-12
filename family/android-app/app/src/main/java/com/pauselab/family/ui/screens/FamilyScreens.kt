package com.pauselab.family.ui.screens

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.background
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import com.pauselab.family.data.FamilyApi
import com.pauselab.family.data.Prefs
import kotlinx.coroutines.launch
import androidx.compose.runtime.rememberCoroutineScope

/**
 * 家人端 - 简单 3 屏:登录 / 待办 / 设置
 * 真正的产品化需要后端提供 GET /api/v1/family/pending 等端点列出 push 到本家人的 record,
 * 这里复用 elder/OCR_v2 的同一账号体系 + /api/v1/feedback 推反馈。
 */

@Composable
fun LoginScreen(onLogged: () -> Unit) {
    var uid by remember { mutableStateOf("") }
    var pwd by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var err by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()
    val ctx = LocalContext.current

    Scaffold(topBar = { CenterTopBar("PauseLab - 家人端") }) { padding ->
        Column(
            modifier = Modifier.fillMaxSize().padding(padding).padding(horizontal = 24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Spacer(Modifier.height(40.dp))
            Box(modifier = Modifier.size(200.dp).clip(RoundedCornerShape(36.dp)).background(MaterialTheme.colorScheme.surfaceContainerHighest), contentAlignment = Alignment.Center) {
                Icon(Icons.Rounded.FamilyRestroom, null, modifier = Modifier.size(96.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Spacer(Modifier.height(24.dp))
            OutlinedTextField(value = uid, onValueChange = { uid = it }, label = { Text("家人账户") },
                leadingIcon = { Icon(Icons.Rounded.AccountCircle, null) }, singleLine = true,
                modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp))
            Spacer(Modifier.height(8.dp))
            OutlinedTextField(value = pwd, onValueChange = { pwd = it }, label = { Text("密码") },
                leadingIcon = { Icon(Icons.Rounded.LockOpen, null) },
                visualTransformation = PasswordVisualTransformation(),
                keyboardOptions = androidx.compose.foundation.text.KeyboardOptions(keyboardType = KeyboardType.Password),
                singleLine = true, modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp))
            if (err != null) Text(err!!, color = MaterialTheme.colorScheme.error)
            Spacer(Modifier.height(20.dp))
            Button(
                onClick = {
                    if (uid.isBlank() || pwd.isBlank()) { err = "请填写完整"; return@Button }
                    busy = true; err = null
                    scope.launch {
                        val r = FamilyApi.login(uid, pwd)
                        busy = false
                        if (r != null) {
                            Prefs.saveAuth(ctx, r.token, r.user.user_id, r.user.nickname)
                            onLogged()
                        } else err = "登录失败,请检查账号或密码"
                    }
                },
                modifier = Modifier.fillMaxWidth().height(56.dp),
                enabled = !busy,
            ) {
                Icon(Icons.Rounded.CheckCircle, null); Spacer(Modifier.width(8.dp)); Text("登录")
            }
            Spacer(Modifier.height(16.dp))
            Text("提示:家人端和老人端共用同一账号体系。还没有账号,请联系老人或在老人端先注册。",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(horizontal = 8.dp))
        }
    }
}

@Composable
fun HomeScreen(onOpenRecord: (String) -> Unit, onSettings: () -> Unit) {
    Scaffold(
        topBar = { CenterTopBar("家人端") },
        bottomBar = { FamilyBottomNav(current = FamilyTab.Home, onSelect = {}) },
    ) { padding ->
        Column(modifier = Modifier.fillMaxSize().padding(padding).padding(16.dp)) {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(20.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("家人端", style = MaterialTheme.typography.headlineMedium)
                    Spacer(Modifier.height(8.dp))
                    Text("等待您反馈的广告会显示在下方", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            Spacer(Modifier.height(16.dp))
            // 待办列表占位 — 真实部署需要后端提供 GET /api/v1/family/pending 端点
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(20.dp)) {
                    Text("暂无可处理的请求", style = MaterialTheme.typography.titleMedium)
                    Spacer(Modifier.height(8.dp))
                    Text("说明:当前 backend 没有\"家人端待办列表\"端点(需要后端补)。\n实际部署流程:老人端 → POST /api/v1/detect → 后端写入记录 → 家人端查 GET /api/v1/family/pending → 家人端对每条 record POST /api/v1/feedback。",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            Spacer(Modifier.height(16.dp))
            Text("调试:可手动 POST /api/v1/feedback 来给某条 record 反馈", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(24.dp))
            Button(onClick = onSettings, modifier = Modifier.fillMaxWidth()) {
                Icon(Icons.Rounded.Settings, null); Spacer(Modifier.width(8.dp)); Text("设置")
            }
        }
    }
}

@Composable
fun SettingsScreen(onBack: () -> Unit, onLogout: () -> Unit) {
    val ctx = LocalContext.current
    var baseUrl by remember { mutableStateOf(Prefs.getBaseUrl(ctx)) }
    val scope = rememberCoroutineScope()
    var fontScale by remember { mutableStateOf(Prefs.getFontScale(ctx)) }
    val theme = remember { mutableStateOf(Prefs.getTheme(ctx)) }

    Scaffold(topBar = { CenterTopBar("家人端 - 设置", showBack = true, onBack = onBack) }) { padding ->
        Column(modifier = Modifier.fillMaxSize().padding(padding).padding(16.dp).verticalScroll(rememberScrollState())) {
            Text("后端地址", style = MaterialTheme.typography.headlineSmall)
            OutlinedTextField(value = baseUrl, onValueChange = { baseUrl = it }, label = { Text("API 地址") },
                singleLine = true, modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp))
            Spacer(Modifier.height(8.dp))
            Button(onClick = {
                Prefs.setBaseUrl(ctx, baseUrl.trim())
                scope.launch { /* refresh */ }
            }, modifier = Modifier.fillMaxWidth()) { Text("保存") }
            Spacer(Modifier.height(16.dp))
            Text("字体大小", style = MaterialTheme.typography.headlineSmall)
            Row(modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp), horizontalArrangement = Arrangement.Center) {
                FilledIconButton(onClick = { fontScale = (fontScale - 0.1f).coerceIn(0.8f, 1.5f); Prefs.setFontScale(ctx, fontScale) }) { Icon(Icons.Rounded.TextDecrease, null) }
                Spacer(Modifier.width(16.dp)); Text("${(fontScale * 100).toInt()}%")
                Spacer(Modifier.width(16.dp))
                FilledIconButton(onClick = { fontScale = (fontScale + 0.1f).coerceIn(0.8f, 1.5f); Prefs.setFontScale(ctx, fontScale) }) { Icon(Icons.Rounded.TextIncrease, null) }
            }
            Spacer(Modifier.height(16.dp))
            Text("主题", style = MaterialTheme.typography.headlineSmall)
            Row(modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp), horizontalArrangement = Arrangement.Center) {
                FilterChip(selected = theme.value == "system", onClick = { theme.value = "system"; Prefs.setTheme(ctx, "system") }, label = { Text("跟随系统") })
                Spacer(Modifier.width(8.dp))
                FilterChip(selected = theme.value == "light", onClick = { theme.value = "light"; Prefs.setTheme(ctx, "light") }, label = { Text("浅色") })
                Spacer(Modifier.width(8.dp))
                FilterChip(selected = theme.value == "dark", onClick = { theme.value = "dark"; Prefs.setTheme(ctx, "dark") }, label = { Text("深色") })
            }
            Spacer(Modifier.height(24.dp))
            Button(onClick = onLogout, modifier = Modifier.fillMaxWidth(),
                colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.errorContainer, contentColor = MaterialTheme.colorScheme.onErrorContainer)) {
                Icon(Icons.Rounded.Logout, null); Spacer(Modifier.width(8.dp)); Text("退出登录")
            }
        }
    }
}

enum class FamilyTab(val icon: androidx.compose.ui.graphics.vector.ImageVector, val label: String) {
    Home(Icons.Rounded.Inbox, "待办"),
    History(Icons.Rounded.History, "历史"),
}

@Composable
fun FamilyBottomNav(current: FamilyTab, onSelect: (FamilyTab) -> Unit) {
    NavigationBar(containerColor = MaterialTheme.colorScheme.surfaceContainer) {
        FamilyTab.values().forEach { tab ->
            NavigationBarItem(selected = current == tab, onClick = { onSelect(tab) },
                icon = { Icon(tab.icon, tab.label) }, label = { Text(tab.label, style = MaterialTheme.typography.labelMedium) })
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CenterTopBar(title: String, showBack: Boolean = false, onBack: () -> Unit = {}) {
    TopAppBar(
        title = { Text(title, style = MaterialTheme.typography.titleLarge, modifier = Modifier.fillMaxWidth(), textAlign = androidx.compose.ui.text.style.TextAlign.Center) },
        navigationIcon = { if (showBack) IconButton(onClick = onBack) { Icon(Icons.Rounded.ArrowBack, null) } },
        actions = { Spacer(Modifier.width(48.dp)) },
    )
}
