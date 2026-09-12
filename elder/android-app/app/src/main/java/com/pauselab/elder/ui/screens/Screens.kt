package com.pauselab.elder.ui.screens

import android.content.Intent
import android.net.Uri
import android.provider.MediaStore
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pauselab.elder.data.*
import com.pauselab.elder.ui.components.*
import com.pauselab.elder.ui.theme.AppColors
import com.pauselab.elder.ui.theme.LocalFontScale
import com.pauselab.elder.viewmodel.MainViewModel
import kotlinx.coroutines.launch
import java.text.SimpleDateFormat
import java.util.*

// =================================================================
// 1. 登录
// =================================================================
@Composable
fun LoginScreen(vm: MainViewModel, onLogged: () -> Unit, onGoRegister: () -> Unit) {
    val s by vm.state.collectAsState()
    var uid by remember { mutableStateOf("") }
    var pwd by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var err by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()

    Scaffold(
        topBar = { SimpleTopBar(title = "PauseLab 广告检测 - 老人端", showBack = false) }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(horizontal = 24.dp)
                .verticalScroll(rememberScrollState()),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Spacer(Modifier.height(40.dp))
            // 200dp LOGO 占位
            Box(
                modifier = Modifier
                    .size(200.dp)
                    .clip(RoundedCornerShape(36.dp))
                    .background(MaterialTheme.colorScheme.surfaceContainerHighest),
                contentAlignment = Alignment.Center,
            ) { Icon(Icons.Rounded.ShieldPerson, contentDescription = null, modifier = Modifier.size(96.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant) }
            Spacer(Modifier.height(24.dp))

            OutlinedTextField(
                value = uid, onValueChange = { uid = it },
                label = { Text("用户") },
                placeholder = { Text("填写用户账号") },
                leadingIcon = { Icon(Icons.Rounded.AccountCircle, null) },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
            )
            Spacer(Modifier.height(8.dp))
            OutlinedTextField(
                value = pwd, onValueChange = { pwd = it },
                label = { Text("密码") },
                placeholder = { Text("输入您设置的密码") },
                leadingIcon = { Icon(Icons.Rounded.LockOpen, null) },
                visualTransformation = PasswordVisualTransformation(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
            )
            if (err != null) {
                Spacer(Modifier.height(4.dp))
                Text(err!!, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
            }
            Spacer(Modifier.height(20.dp))
            Button(
                onClick = {
                    if (uid.isBlank() || pwd.isBlank()) { err = "请填写用户和密码"; return@Button }
                    busy = true; err = null
                    scope.launch {
                        val r = vm.login(uid, pwd)
                        busy = false
                        if (r.isSuccess) onLogged() else err = r.exceptionOrNull()?.message ?: "登录失败"
                    }
                },
                modifier = Modifier.fillMaxWidth().height(56.dp),
                enabled = !busy,
            ) {
                Icon(Icons.Rounded.CheckCircle, null)
                Spacer(Modifier.width(8.dp))
                Text("登录")
            }
            Spacer(Modifier.height(8.dp))
            Button(
                onClick = onGoRegister,
                modifier = Modifier.fillMaxWidth().height(56.dp),
                colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.secondaryContainer, contentColor = MaterialTheme.colorScheme.onSecondaryContainer),
            ) {
                Icon(Icons.Rounded.Login, null)
                Spacer(Modifier.width(8.dp))
                Text("注册")
            }
        }
    }
}

// =================================================================
// 2. 注册
// =================================================================
@Composable
fun RegisterScreen(vm: MainViewModel, onBack: () -> Unit, onRegistered: () -> Unit) {
    val ctx = LocalContext.current
    var uid by remember { mutableStateOf("") }
    var pwd by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var err by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()

    Scaffold(
        topBar = { SimpleTopBar(title = "用户注册页", showBack = true, onBack = onBack) }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize().padding(padding)
                .padding(horizontal = 24.dp)
                .verticalScroll(rememberScrollState()),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Spacer(Modifier.height(24.dp))
            Box(
                modifier = Modifier
                    .size(200.dp).clip(RoundedCornerShape(36.dp))
                    .background(MaterialTheme.colorScheme.surfaceContainerHighest),
                contentAlignment = Alignment.Center,
            ) { Icon(Icons.Rounded.ShieldPerson, contentDescription = null, modifier = Modifier.size(96.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant) }
            Spacer(Modifier.height(16.dp))
            Text("用户注册", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
            Spacer(Modifier.height(8.dp))
            OutlinedTextField(
                value = uid, onValueChange = { uid = it },
                label = { Text("用户注册") },
                placeholder = { Text("填写用户账号(推荐手机号)") },
                leadingIcon = { Icon(Icons.Rounded.AccountCircle, null) },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
            )
            Spacer(Modifier.height(4.dp))
            OutlinedTextField(
                value = pwd, onValueChange = { pwd = it },
                label = { Text("设置密码") },
                placeholder = { Text("输入您想要设置的密码") },
                leadingIcon = { Icon(Icons.Rounded.LockOpen, null) },
                visualTransformation = PasswordVisualTransformation(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
            )
            if (err != null) {
                Text(err!!, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
            }
            Spacer(Modifier.height(16.dp))
            Button(
                onClick = {
                    if (uid.isBlank() || pwd.isBlank()) { err = "请填写账号和密码"; return@Button }
                    if (pwd.length < 4) { err = "密码至少 4 位"; return@Button }
                    busy = true; err = null
                    scope.launch {
                        val r = vm.register(uid, pwd, "老人用户")
                        busy = false
                        if (r.isSuccess) {
                            onRegistered()  // 注册成功 → 回登录
                        } else err = r.exceptionOrNull()?.message ?: "注册失败"
                    }
                },
                modifier = Modifier.fillMaxWidth().height(56.dp),
                enabled = !busy,
            ) {
                Icon(Icons.Rounded.Login, null)
                Spacer(Modifier.width(8.dp))
                Text("注册")
            }
        }
    }
}

// =================================================================
// 3. 首页
// =================================================================
@Composable
fun HomeScreen(vm: MainViewModel, onGoDetection: () -> Unit, onGoList: () -> Unit, onOpenMessage: (PendingMessage) -> Unit) {
    val s by vm.state.collectAsState()
    val greeting = remember { greetingByHour() }
    val ctx = LocalContext.current

    val pickImage = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri: Uri? ->
        if (uri != null) {
            vm.detectFile(uri, ctx)
            onGoDetection()
        }
    }
    val pickAudio = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri: Uri? ->
        if (uri != null) {
            vm.detectFile(uri, ctx)
            onGoDetection()
        }
    }
    val pickVideo = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri: Uri? ->
        if (uri != null) {
            vm.detectFile(uri, ctx)
            onGoDetection()
        }
    }

    val hasMsg = s.pendingMessages.isNotEmpty()

    Scaffold(
        topBar = { SimpleTopBar(title = "PauseLab 广告检测 - 老人端", showBack = false, action = TopBarAction.Settings) },
        bottomBar = { BottomNav(current = NavTab.Home) },
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize().padding(padding)
                .padding(horizontal = 16.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Spacer(Modifier.height(8.dp))
            Text(greeting, style = MaterialTheme.typography.headlineLarge, fontWeight = FontWeight.SemiBold)
            Spacer(Modifier.height(16.dp))
            Box(
                modifier = Modifier
                    .size(128.dp).clip(RoundedCornerShape(24.dp))
                    .background(MaterialTheme.colorScheme.surfaceContainerHighest),
                contentAlignment = Alignment.Center,
            ) { Icon(Icons.Rounded.AccountCircle, contentDescription = null, modifier = Modifier.size(64.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant) }
            Spacer(Modifier.height(12.dp))
            Text(s.nickname, style = MaterialTheme.typography.headlineMedium)
            Spacer(Modifier.height(32.dp))

            // 两个大尺寸 FAB 横向并排
            Row(horizontalArrangement = Arrangement.spacedBy(28.dp), verticalAlignment = Alignment.CenterVertically) {
                LargeFab(icon = Icons.Rounded.PhotoCamera, contentDescription = "拍照检查", onClick = { pickImage.launch("image/*") })
                LargeFab(icon = Icons.Rounded.Mic, contentDescription = "录音检查", onClick = { pickAudio.launch("audio/*") })
            }
            Spacer(Modifier.height(20.dp))
            StandardButton(
                text = "拍视频 / 选视频",
                icon = Icons.Rounded.Videocam,
                onClick = { pickVideo.launch("video/*") },
                modifier = Modifier.width(280.dp),
            )

            Spacer(Modifier.height(24.dp))
            if (hasMsg) {
                SnackbarMsg(text = "家人回复了您的消息", action = "查看", onClick = {
                    s.pendingMessages.firstOrNull()?.let { onOpenMessage(it) }
                })
            }
        }
    }
}

@Composable
private fun LargeFab(icon: androidx.compose.ui.graphics.vector.ImageVector, contentDescription: String, onClick: () -> Unit) {
    FloatingActionButton(
        onClick = onClick,
        modifier = Modifier.size(96.dp),
        shape = RoundedCornerShape(28.dp),
        containerColor = MaterialTheme.colorScheme.primaryContainer,
        contentColor = MaterialTheme.colorScheme.onPrimaryContainer,
        elevation = FloatingActionButtonDefaults.elevation(defaultElevation = 6.dp, pressedElevation = 12.dp),
    ) { Icon(icon, contentDescription, modifier = Modifier.size(36.dp)) }
}

// =================================================================
// 4. 列表
// =================================================================
@Composable
fun ListScreen(vm: MainViewModel, onOpenDetail: (DetectionRecord) -> Unit) {
    val s by vm.state.collectAsState()
    var query by remember { mutableStateOf("") }

    val filtered = remember(s.history, query) {
        if (query.isBlank()) s.history
        else s.history.filter {
            it.text.contains(query, ignoreCase = true) || it.media_name.contains(query, ignoreCase = true)
        }
    }

    Scaffold(
        topBar = { SimpleTopBar(title = "历史记录", showBack = false, action = TopBarAction.Settings) },
        bottomBar = { BottomNav(current = NavTab.List) },
    ) { padding ->
        Column(modifier = Modifier.fillMaxSize().padding(padding).padding(horizontal = 16.dp)) {
            Spacer(Modifier.height(8.dp))
            SearchBar(query = query, onQueryChange = { query = it })
            Spacer(Modifier.height(12.dp))
            if (filtered.isEmpty()) {
                EmptyState(text = if (s.history.isEmpty()) "还没有识别记录,先去首页拍一张试试" else "没找到匹配的记录")
            } else {
                CardGroup(items = filtered.map { r ->
                    val icon = when (r.media_kind) { "audio" -> Icons.Rounded.GraphicEq; "video" -> Icons.Rounded.Movie; else -> Icons.Rounded.PhotoLibrary }
                    val trailing = if (r.family_feedback == "approve") RightChip("已同意", AppColors.ok)
                                   else if (r.family_feedback == "reject") RightChip("已提醒", MaterialTheme.colorScheme.error)
                                   else null
                    val unread = s.pendingMessages.any { it.record_id == r.record_id }
                    ListRow(
                        leadingIcon = if (r.family_feedback != null) Icons.Rounded.Person else icon,
                        leadingTinted = r.family_feedback != null,
                        unreadBadge = unread,
                        title = r.media_name.ifBlank { "未命名" },
                        subtitle = r.text.take(30).ifBlank { "(无文字)" },
                        trailing = trailing ?: IconChevronRight(),
                        onClick = { onOpenDetail(r) }
                    )
                })
            }
        }
    }
}

// =================================================================
// 5. 我的
// =================================================================
@Composable
fun MeScreen(vm: MainViewModel, onSettings: () -> Unit, onFamily: () -> Unit, onNewbie: () -> Unit, onLogout: () -> Unit) {
    val s by vm.state.collectAsState()
    Scaffold(
        topBar = { SimpleTopBar(title = "我的", showBack = false, action = TopBarAction.Settings) },
        bottomBar = { BottomNav(current = NavTab.Me) },
    ) { padding ->
        Column(
            modifier = Modifier.fillMaxSize().padding(padding).padding(horizontal = 16.dp).verticalScroll(rememberScrollState()),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Spacer(Modifier.height(16.dp))
            Box(modifier = Modifier.size(128.dp).clip(RoundedCornerShape(24.dp)).background(MaterialTheme.colorScheme.surfaceContainerHighest),
                contentAlignment = Alignment.Center) { Icon(Icons.Rounded.AccountCircle, null, modifier = Modifier.size(64.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant) }
            Spacer(Modifier.height(12.dp))
            Text("用户ID:${s.userId}", style = MaterialTheme.typography.headlineMedium)
            Spacer(Modifier.height(4.dp))
            Text("昵称:${s.nickname}", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(24.dp))
            BtnFilled("新手指引", Icons.Rounded.Lightbulb, onClick = onNewbie, modifier = Modifier.width(300.dp))
            Spacer(Modifier.height(12.dp))
            BtnFilled("绑定家人端用户", Icons.Rounded.PersonAdd, onClick = onFamily, modifier = Modifier.width(300.dp))
            Spacer(Modifier.height(12.dp))
            BtnFilled("设置", Icons.Rounded.Settings, onClick = onSettings, modifier = Modifier.width(300.dp))
            Spacer(Modifier.height(12.dp))
            ExtendedFloatingActionButton(
                onClick = onLogout,
                modifier = Modifier.width(300.dp).height(56.dp),
                containerColor = MaterialTheme.colorScheme.errorContainer,
                contentColor = MaterialTheme.colorScheme.onErrorContainer,
            ) {
                Icon(Icons.Rounded.Close, null); Spacer(Modifier.width(8.dp)); Text("退出登录")
            }
            Spacer(Modifier.height(80.dp))
        }
    }
}

@Composable
private fun BtnFilled(text: String, icon: androidx.compose.ui.graphics.vector.ImageVector, onClick: () -> Unit, modifier: Modifier = Modifier) {
    Button(
        onClick = onClick,
        modifier = modifier.height(56.dp),
        shape = CircleShape,
    ) {
        Icon(icon, null); Spacer(Modifier.width(8.dp)); Text(text)
    }
}

// =================================================================
// 6. 检测页(加载 + 结果)
// =================================================================
@Composable
fun DetectionScreen(vm: MainViewModel, onBack: () -> Unit, onRead: () -> Unit) {
    val s by vm.state.collectAsState()
    val det = s.currentDetection
    val loading = s.isLoading && det == null

    Scaffold(
        topBar = { SimpleTopBar(title = "广告识别检测页", showBack = true, onBack = onBack) },
        floatingActionButton = {
            if (det != null) FloatingActionButton(
                onClick = {
                    val speakText = buildString {
                        append(det.text)
                        append("。风险等级:")
                        append(riskName(det.risk_level))
                        if (det.risk_tags.isNotEmpty()) {
                            append("。风险标签:")
                            append(det.risk_tags.joinToString(","))
                        }
                    }
                    vm.speak(speakText); onRead()
                },
                containerColor = MaterialTheme.colorScheme.primaryContainer,
                contentColor = MaterialTheme.colorScheme.onPrimaryContainer,
            ) { Icon(Icons.Rounded.VolumeUp, "朗读") }
        }
    ) { padding ->
        Column(
            modifier = Modifier.fillMaxSize().padding(padding).padding(16.dp).verticalScroll(rememberScrollState()),
        ) {
            Card(modifier = Modifier.fillMaxWidth().heightIn(min = 550.dp), shape = RoundedCornerShape(24.dp)) {
                Column(modifier = Modifier.padding(0.dp)) {
                    Box(
                        modifier = Modifier.fillMaxWidth().height(120.dp)
                            .background(MaterialTheme.colorScheme.surfaceContainerHigh),
                        contentAlignment = Alignment.Center,
                    ) { Icon(Icons.Rounded.FilePresent, null, modifier = Modifier.size(80.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant) }
                    Column(modifier = Modifier.padding(20.dp)) {
                        Text(det?.media_name ?: "正在识别…", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                        Spacer(Modifier.height(4.dp))
                        Text(det?.text ?: "", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Spacer(Modifier.height(16.dp))
                        if (loading) {
                            Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth().padding(32.dp)) {
                                LoadingIndicator()
                                Spacer(Modifier.height(16.dp))
                                Text("正在分析广告风险…", style = MaterialTheme.typography.bodyMedium)
                            }
                        } else if (det != null) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Text(riskName(det.risk_level),
                                    style = MaterialTheme.typography.headlineLarge,
                                    color = riskColor(det.risk_level))
                                Text(det.is_ad?.let { if (it == 1) "已识别为广告" else "未识别为广告" } ?: "未识别", style = MaterialTheme.typography.bodyMedium)
                            }
                            Spacer(Modifier.height(8.dp))
                            if (det.risk_tags.isNotEmpty()) {
                                androidx.compose.foundation.layout.FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                    det.risk_tags.forEach { tag -> AssistChip(onClick = {}, label = { Text(tag) }) }
                                }
                            }
                        }
                    }
                }
            }
            Spacer(Modifier.height(16.dp))
            // 错误信息
            s.errorMessage?.let { msg ->
                Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer)) {
                    Row(modifier = Modifier.padding(12.dp)) {
                        Icon(Icons.Rounded.Error, null, tint = MaterialTheme.colorScheme.onErrorContainer)
                        Spacer(Modifier.width(8.dp))
                        Text(msg, color = MaterialTheme.colorScheme.onErrorContainer)
                    }
                }
            }
        }
    }
}

// =================================================================
// 7. 详情页
// =================================================================
@Composable
fun DetailScreen(vm: MainViewModel, recordId: String, onBack: () -> Unit) {
    val s by vm.state.collectAsState()
    val r = remember(s.history, recordId) { s.history.find { it.record_id == recordId } }
    LaunchedEffect(recordId) { vm.popMessages() }

    val df = remember { SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.CHINA) }

    Scaffold(
        topBar = { SimpleTopBar(title = (r?.media_name ?: "广告详情") + "详情", showBack = true, onBack = onBack) },
        floatingActionButton = {
            FloatingActionButton(
                onClick = { r?.let { vm.speak(it.text) } },
                containerColor = MaterialTheme.colorScheme.primaryContainer,
                contentColor = MaterialTheme.colorScheme.onPrimaryContainer,
            ) { Icon(Icons.Rounded.VolumeUp, "朗读") }
        }
    ) { padding ->
        Column(modifier = Modifier.fillMaxSize().padding(padding).padding(16.dp).verticalScroll(rememberScrollState())) {
            if (r == null) {
                EmptyState("记录不存在或正在加载")
            } else {
                Card(modifier = Modifier.fillMaxWidth().heightIn(min = 550.dp), shape = RoundedCornerShape(24.dp)) {
                    Column {
                        Box(modifier = Modifier.fillMaxWidth().height(120.dp).background(MaterialTheme.colorScheme.surfaceContainerHigh),
                            contentAlignment = Alignment.Center) { Icon(Icons.Rounded.FilePresent, null, modifier = Modifier.size(80.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant) }
                        Column(modifier = Modifier.padding(20.dp)) {
                            Text(r.media_name.ifBlank { "广告" }, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                            Spacer(Modifier.height(4.dp))
                            Text(df.format(Date(r.created_at * 1000)), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            Spacer(Modifier.height(12.dp))
                            Text(r.text.ifBlank { "(无文字)" }, style = MaterialTheme.typography.bodyLarge)
                            Spacer(Modifier.height(16.dp))
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Text(riskName(r.risk_level), style = MaterialTheme.typography.headlineMedium, color = riskColor(r.risk_level))
                                Text(r.is_ad?.let { if (it == 1) "已识别为广告" else "未识别为广告" } ?: "未识别", style = MaterialTheme.typography.bodyMedium)
                            }
                            if (r.risk_tags.isNotEmpty()) {
                                Spacer(Modifier.height(8.dp))
                                androidx.compose.foundation.layout.FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                    r.risk_tags.forEach { tag -> AssistChip(onClick = {}, label = { Text(tag) }) }
                                }
                            }
                            if (r.family_feedback != null) {
                                Spacer(Modifier.height(20.dp))
                                Card(
                                    modifier = Modifier.fillMaxWidth(),
                                    colors = CardDefaults.cardColors(
                                        containerColor = if (r.family_feedback == "approve") AppColors.okBg else MaterialTheme.colorScheme.errorContainer
                                    )
                                ) {
                                    Row(modifier = Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                                        Icon(
                                            if (r.family_feedback == "approve") Icons.Rounded.CheckCircle else Icons.Rounded.Cancel,
                                            null,
                                            tint = if (r.family_feedback == "approve") AppColors.ok else MaterialTheme.colorScheme.error
                                        )
                                        Spacer(Modifier.width(8.dp))
                                        Column {
                                            Text("家人反馈:${if (r.family_feedback == "approve") "同意购买" else "不建议购买"}", style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium)
                                            if (!r.family_comment.isNullOrBlank()) {
                                                Text("\"${r.family_comment}\"", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

// =================================================================
// 8. 绑定家人
// =================================================================
@Composable
fun FamilyBindingScreen(vm: MainViewModel, onBack: () -> Unit) {
    val s by vm.state.collectAsState()
    var uid by remember { mutableStateOf("") }
    var nick by remember { mutableStateOf("") }
    val scope = rememberCoroutineScope()

    LaunchedEffect(Unit) { vm.loadFamily() }

    Scaffold(
        topBar = { SimpleTopBar(title = "绑定家人端用户", showBack = true, onBack = onBack) }
    ) { padding ->
        Column(modifier = Modifier.fillMaxSize().padding(padding).padding(horizontal = 16.dp).verticalScroll(rememberScrollState())) {
            Spacer(Modifier.height(8.dp))
            OutlinedTextField(
                value = uid, onValueChange = { uid = it },
                label = { Text("家人账户ID") },
                leadingIcon = { Icon(Icons.Rounded.Diversity4, null) },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
            )
            Spacer(Modifier.height(4.dp))
            OutlinedTextField(
                value = nick, onValueChange = { nick = it },
                label = { Text("家人账户备注") },
                placeholder = { Text("可以填写您对此家人的称呼") },
                supportingText = { Text("可以填写您对此家人的称呼") },
                leadingIcon = { Icon(Icons.Rounded.Group, null) },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
            )
            Spacer(Modifier.height(16.dp))
            Button(
                onClick = {
                    if (uid.isBlank()) return@Button
                    scope.launch {
                        vm.bindFamily(uid, nick.ifBlank { uid })
                    }
                    uid = ""; nick = ""
                },
                modifier = Modifier.fillMaxWidth().height(56.dp),
            ) {
                Icon(Icons.Rounded.PersonAdd, null); Spacer(Modifier.width(8.dp)); Text("绑定此家人账户")
            }

            Spacer(Modifier.height(16.dp))
            Text("已绑定的家人", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Medium)
            Spacer(Modifier.height(8.dp))

            if (s.familyBindings.isEmpty()) {
                EmptyState("暂未绑定家人")
            } else {
                CardGroup(items = s.familyBindings.map { b ->
                    ListRow(
                        leadingIcon = Icons.Rounded.Person,
                        leadingTinted = false,
                        title = (b.nickname.ifBlank { b.family_user_id }) + if (b.status == "pending") " (等待确认)" else "",
                        subtitle = "家人ID:${b.family_user_id}",
                        trailing = Icon(Icons.Rounded.Delete, "解除", tint = MaterialTheme.colorScheme.error),
                        onClick = { vm.unbindFamily(b.binding_id) }
                    )
                })
            }
        }
    }
}

// =================================================================
// 9. 设置
// =================================================================
@Composable
fun SettingsScreen(vm: MainViewModel, onBack: () -> Unit) {
    val s by vm.state.collectAsState()
    var nick by remember(s.nickname) { mutableStateOf(s.nickname) }
    var oldPwd by remember { mutableStateOf("") }
    var newPwd by remember { mutableStateOf("") }
    var newPwd2 by remember { mutableStateOf("") }
    var baseUrl by remember(s.baseUrl) { mutableStateOf(s.baseUrl) }
    var msg by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()

    Scaffold(
        topBar = { SimpleTopBar(title = "设置", showBack = true, onBack = onBack) }
    ) { padding ->
        Column(modifier = Modifier.fillMaxSize().padding(padding).padding(horizontal = 16.dp).verticalScroll(rememberScrollState())) {
            Spacer(Modifier.height(8.dp))
            // 1. 后端地址
            Text("后端地址", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Medium)
            OutlinedTextField(
                value = baseUrl, onValueChange = { baseUrl = it },
                label = { Text("后端 API 地址") },
                placeholder = { Text("例如 http://10.0.2.2:8000/") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
            )
            Spacer(Modifier.height(8.dp))
            Button(onClick = { vm.setBaseUrl(baseUrl.trim()); msg = "后端地址已保存" }, modifier = Modifier.fillMaxWidth()) {
                Text("保存后端地址")
            }

            Spacer(Modifier.height(16.dp))
            Text("修改用户名", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Medium)
            OutlinedTextField(value = nick, onValueChange = { nick = it },
                label = { Text("新用户名") }, leadingIcon = { Icon(Icons.Rounded.Search, null) },
                singleLine = true, modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp))
            Spacer(Modifier.height(8.dp))
            Button(onClick = {
                if (nick.isBlank()) { msg = "请输入新用户名"; return@Button }
                scope.launch {
                    val r = vm.updateNickname(nick)
                    msg = if (r.isSuccess) "用户名已更新" else r.exceptionOrNull()?.message ?: "失败"
                }
            }, modifier = Modifier.fillMaxWidth()) {
                Icon(Icons.Rounded.CheckCircle, null); Spacer(Modifier.width(8.dp)); Text("确认修改用户名")
            }

            Spacer(Modifier.height(16.dp))
            Text("字体大小调整", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Medium)
            Row(modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                FilledIconButton(onClick = { vm.setFontScale((s.fontScale - 0.1f).coerceIn(0.8f, 1.5f)) }) { Icon(Icons.Rounded.TextDecrease, null) }
                Spacer(Modifier.width(16.dp))
                Text("${(s.fontScale * 100).toInt()}%", style = MaterialTheme.typography.titleLarge)
                Spacer(Modifier.width(16.dp))
                FilledIconButton(onClick = { vm.setFontScale((s.fontScale + 0.1f).coerceIn(0.8f, 1.5f)) }) { Icon(Icons.Rounded.TextIncrease, null) }
            }

            Spacer(Modifier.height(16.dp))
            Text("主题", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Medium)
            Row(modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp), horizontalArrangement = Arrangement.Center) {
                FilterChip(selected = s.theme == "system", onClick = { vm.setTheme("system") }, label = { Text("跟随系统") })
                Spacer(Modifier.width(8.dp))
                FilterChip(selected = s.theme == "light", onClick = { vm.setTheme("light") }, label = { Text("浅色") })
                Spacer(Modifier.width(8.dp))
                FilterChip(selected = s.theme == "dark", onClick = { vm.setTheme("dark") }, label = { Text("深色") })
            }

            Spacer(Modifier.height(16.dp))
            Text("修改密码", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Medium)
            OutlinedTextField(value = oldPwd, onValueChange = { oldPwd = it }, label = { Text("旧密码") }, leadingIcon = { Icon(Icons.Rounded.Lock, null) },
                visualTransformation = PasswordVisualTransformation(), singleLine = true, modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp))
            OutlinedTextField(value = newPwd, onValueChange = { newPwd = it }, label = { Text("新密码") }, leadingIcon = { Icon(Icons.Rounded.Lock, null) },
                visualTransformation = PasswordVisualTransformation(), singleLine = true, modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp))
            OutlinedTextField(value = newPwd2, onValueChange = { newPwd2 = it }, label = { Text("确认新密码") }, leadingIcon = { Icon(Icons.Rounded.Lock, null) },
                visualTransformation = PasswordVisualTransformation(), singleLine = true, modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp))
            Spacer(Modifier.height(8.dp))
            Button(onClick = {
                if (oldPwd.isBlank() || newPwd.isBlank() || newPwd2.isBlank()) { msg = "请填写完整"; return@Button }
                if (newPwd != newPwd2) { msg = "两次输入的新密码不一致"; return@Button }
                scope.launch {
                    val r = vm.changePassword(oldPwd, newPwd)
                    msg = if (r.isSuccess) "密码修改成功" else r.exceptionOrNull()?.message ?: "修改失败"
                    if (r.isSuccess) { oldPwd = ""; newPwd = ""; newPwd2 = "" }
                }
            }, modifier = Modifier.fillMaxWidth()) {
                Icon(Icons.Rounded.CheckCircle, null); Spacer(Modifier.width(8.dp)); Text("确认修改密码")
            }
            msg?.let { Spacer(Modifier.height(12.dp)); Text(it, color = MaterialTheme.colorScheme.primary) }
            Spacer(Modifier.height(32.dp))
        }
    }
}

// =================================================================
// 10. 新手指引
// =================================================================
@Composable
fun NewbieGuideScreen(onBack: () -> Unit, onGoHome: () -> Unit) {
    Scaffold(topBar = { SimpleTopBar(title = "新手指引", showBack = true, onBack = onBack) }) { padding ->
        Column(modifier = Modifier.fillMaxSize().padding(padding).padding(16.dp).verticalScroll(rememberScrollState())) {
            Text("欢迎使用 PauseLab", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.SemiBold)
            Spacer(Modifier.height(16.dp))
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(20.dp)) {
                    Text("1. 在首页点击相机/麦克风按钮,上传广告图或录音")
                    Spacer(Modifier.height(8.dp))
                    Text("2. 系统会自动识别内容并判定风险")
                    Spacer(Modifier.height(8.dp))
                    Text("3. 点击\"朗读\"按钮可听风险提示")
                    Spacer(Modifier.height(8.dp))
                    Text("4. 在\"列表\"中查看所有历史记录")
                    Spacer(Modifier.height(8.dp))
                    Text("5. 在\"我的\"中绑定家人,获取家人反馈")
                }
            }
            Spacer(Modifier.height(24.dp))
            Button(onClick = onGoHome, modifier = Modifier.fillMaxWidth().height(56.dp)) {
                Icon(Icons.Rounded.Home, null); Spacer(Modifier.width(8.dp)); Text("去首页看看")
            }
        }
    }
}

// =================================================================
// 辅助
// =================================================================
private fun greetingByHour(): String {
    val h = Calendar.getInstance().get(Calendar.HOUR_OF_DAY)
    return when (h) {
        in 0..5 -> "夜深了"
        in 6..10 -> "早上好!"
        in 11..12 -> "中午好!"
        in 13..17 -> "下午好!"
        else -> "晚上好!"
    }
}

internal fun riskName(r: Int?): String = when (r) {
    2 -> "高风险"
    1 -> "中风险"
    0 -> "低风险"
    null -> "未识别"
    else -> "未识别"
}

@Composable
internal fun riskColor(r: Int?): Color = when (r) {
    2 -> MaterialTheme.colorScheme.error
    1 -> Color(0xFFD97706)
    0 -> AppColors.ok
    else -> MaterialTheme.colorScheme.onSurfaceVariant
}
