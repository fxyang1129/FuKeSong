package com.pauselab.elder.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class LoginRequest(val user_id: String, val password: String)

@Serializable
data class RegisterRequest(val user_id: String, val password: String, val nickname: String = "老人用户")

@Serializable
data class User(
    val user_id: String,
    val nickname: String = "老人用户",
    val avatar_url: String? = null,
    val created_at: Double = 0.0,
)

@Serializable
data class LoginData(
    val token: String,
    val user: User,
)

@Serializable
data class ApiEnvelope<T>(
    val code: Int = 0,
    val message: String = "",
    val data: T? = null,
)

@Serializable
data class FamilyBinding(
    val binding_id: String,
    val family_user_id: String,
    val nickname: String = "",
    val status: String = "pending",
    val created_at: Double = 0.0,
)

@Serializable
data class BindFamilyRequest(val family_user_id: String, val nickname: String)

@Serializable
data class ChangePasswordRequest(val old_password: String, val new_password: String)

@Serializable
data class ChangeNicknameRequest(val nickname: String)

@Serializable
data class DetectResult(
    val record_id: String,
    val type: String = "image",
    val text: String = "",
    val is_ad: Int? = null,
    val risk_level: Int? = null,
    val risk_tags: List<String> = emptyList(),
    val evidence_spans: List<EvidenceSpan> = emptyList(),
    val model_version: String = "rules",
)

@Serializable
data class EvidenceSpan(
    val text: String,
    val risk_tag: String,
    val start: Int,
    val end: Int,
    val rule_id: String,
)

@Serializable
data class DetectionRecord(
    val record_id: String,
    val media_kind: String = "image",
    val media_name: String = "",
    val text: String = "",
    val is_ad: Int? = null,
    val risk_level: Int? = null,
    val risk_tags: List<String> = emptyList(),
    val evidence_spans: List<EvidenceSpan> = emptyList(),
    val family_feedback: String? = null,
    val family_comment: String? = null,
    val family_feedback_at: Double? = null,
    val has_feedback: Boolean = false,
    val created_at: Double = 0.0,
)

@Serializable
data class PendingMessage(
    val record_id: String,
    val media_name: String = "",
    val family_feedback: String? = null,
    val family_comment: String? = null,
)
