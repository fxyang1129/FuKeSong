package com.pauselab.elder.ui.nav

object Routes {
    const val LOGIN = "login"
    const val REGISTER = "register"
    const val HOME = "home"
    const val LIST = "list"
    const val ME = "me"
    const val DETECTION = "detection"
    const val DETAIL = "detail/{recordId}"
    fun detail(id: String) = "detail/$id"
    const val FAMILY = "family"
    const val SETTINGS = "settings"
    const val NEWBIE = "newbie"
}

data class NavAnim(val enter: Int, val exit: Int, val popEnter: Int, val popExit: Int)
// 通过 savedStateHandle 控制动画方向;本工程用默认 fade 简化
