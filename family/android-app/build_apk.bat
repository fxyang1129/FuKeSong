@echo off
REM =================================================================
REM  PauseLab - 老人端 Android 构建脚本
REM  1) 生成签名 keystore (只需首次)
REM  2) 包装 gradle wrapper (首次构建会下载 gradle-wrapper.jar)
REM  3) 构建 release APK
REM =================================================================

setlocal

REM ---- 0) 准备环境 ----
if "%ANDROID_HOME%"=="" (
    echo [WARN] ANDROID_HOME 未设置。请先安装 Android SDK 并设置:
    echo        set ANDROID_HOME=C:\path\to\android-sdk
    echo        set PATH=%%ANDROID_HOME%%\platform-tools;%%ANDROID_HOME%%\tools\bin;%%PATH%%
    exit /b 1
)

if "%JAVA_HOME%"=="" (
    echo [WARN] JAVA_HOME 未设置。请先安装 JDK 17+ 并设置:
    echo        set JAVA_HOME=C:\path\to\jdk-17
    echo        set PATH=%%JAVA_HOME%%\bin;%%PATH%%
    exit /b 1
)

cd /d "%~dp0"

REM ---- 1) 生成 keystore (只跑一次) ----
if not exist "app\keystore.jks" (
    echo [1/3] 生成签名 keystore (app\keystore.jks) ...
    "%JAVA_HOME%\bin\keytool.exe" -genkey -v ^
        -keystore app\keystore.jks ^
        -alias pauselab ^
        -keyalg RSA -keysize 2048 -validity 10000 ^
        -storepass pauselab123 -keypass pauselab123 ^
        -dname "CN=PauseLab, OU=Elder, O=PauseLab, L=SH, ST=SH, C=CN"
    if errorlevel 1 (
        echo [FAIL] keystore 生成失败
        exit /b 1
    )
)

REM ---- 2) 准备 gradle wrapper (首次会下载 gradle-8.10.2) ----
echo [2/3] 准备 gradle wrapper ...
if not exist "gradle\wrapper\gradle-wrapper.jar" (
    echo       未找到 gradle-wrapper.jar,正在下载...
    powershell -Command "Invoke-WebRequest -Uri 'https://raw.githubusercontent.com/gradle/gradle/v8.10.2/gradle/wrapper/gradle-wrapper.jar' -OutFile 'gradle\wrapper\gradle-wrapper.jar'"
    if errorlevel 1 (
        echo [FAIL] gradle-wrapper.jar 下载失败。请检查网络,或手动从 https://gradle.org 下载 gradle 8.10.2 后用 `gradle wrapper` 生成。
        exit /b 1
    )
)

REM ---- 3) 构建 release APK ----
echo [3/3] 构建 release APK ...
call gradlew.bat assembleRelease
if errorlevel 1 (
    echo [FAIL] gradle 构建失败,详见上方输出
    exit /b 1
)

echo.
echo =================================================================
echo  [OK] APK 构建完成!
echo       产物位置: app\\build\\outputs\\apk\\release\\app-release.apk
echo       签名信息: alias=pauselab, storepass=pauselab123
echo =================================================================
endlocal
