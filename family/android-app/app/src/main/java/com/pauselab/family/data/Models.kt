package com.pauselab.family.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class LoginRequest(val user_id: String, val password: String)

@Serializable
data class User(
    val user_id: String,
    val nickname: String = "家人用户",
    val avatar_url: String? = null,
    val created_at: Double = 0.0,
)

@Serializable
data class LoginData(val token: String, val user: User)

@Serializable
data class ApiEnvelope<T>(
    val code: Int = 0,
    val message: String = "",
    val data: T? = null,
)

@Serializable
data class FeedbackRequest(
    val record_id: String,
    val decision: String,        // "approve" / "reject"
    val comment: String = "",
    @SerialName("family_user_id") val family_user_id: String,
)
