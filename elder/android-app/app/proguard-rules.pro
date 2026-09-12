# 保留 Kotlin 元数据
-keepattributes RuntimeVisibleAnnotations
-keepattributes Signature
-keepattributes *Annotation*

# kotlinx.serialization
-keepclassmembers class **$$serializer { *; }
-keepclasseswithmembers class * { kotlinx.serialization.KSerializer serializer(...); }
-keep class kotlinx.serialization.** { *; }

# OkHttp / Okio
-dontwarn okhttp3.**
-dontwarn okio.**

# 保留 Compose runtime / Lifecycle / ViewModel
-keep class androidx.lifecycle.** { *; }
-keep class * extends androidx.lifecycle.ViewModel { *; }
-keepclassmembers class * extends androidx.lifecycle.ViewModel {
    <init>(...);
}

# 应用包
-keep class com.pauselab.elder.** { *; }
