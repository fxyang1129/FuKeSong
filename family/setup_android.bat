@echo off
REM 把老人端 gradle 配置复用一份到家人端(只改包名、SDK 编号等)
setlocal
set SRC=%~dp0..\elder\android-app
set DST=%~dp0android-app

if not exist "%SRC%\build.gradle.kts" (
    echo [FAIL] 找不到 %SRC%\build.gradle.kts
    exit /b 1
)

xcopy /Y /I "%SRC%\build.gradle.kts" "%DST%\build.gradle.kts"
xcopy /Y /I "%SRC%\settings.gradle.kts" "%DST%\settings.gradle.kts"
xcopy /Y /I "%SRC%\gradle.properties" "%DST%\gradle.properties"
xcopy /Y /I "%SRC%\gradle\libs.versions.toml" "%DST%\gradle\libs.versions.toml"
xcopy /Y /I "%SRC%\gradlew.bat" "%DST%\gradlew.bat"

REM app/build.gradle.kts: 改 applicationId 和 namespace
powershell -Command "(Get-Content '%SRC%\app\build.gradle.kts') -replace 'com\.pauselab\.elder', 'com.pauselab.family' | Set-Content '%DST%\app\build.gradle.kts'"

REM AndroidManifest.xml: 改 applicationId / namespace / app name
powershell -Command "(Get-Content '%SRC%\app\src\main\AndroidManifest.xml') -replace 'com\.pauselab\.elder', 'com.pauselab.family' -replace 'PauseLabApp', 'FamilyApp' -replace 'MainActivity', 'FamilyMainActivity' -replace 'PauseLab', 'PauseLab-Family' | Set-Content '%DST%\app\src\main\AndroidManifest.xml'"

REM 资源 / themes / strings 复制
xcopy /Y /I "%SRC%\app\src\main\res\values" "%DST%\app\src\main\res\values\"
xcopy /Y /I "%SRC%\app\src\main\res\xml" "%DST%\app\src\main\res\xml\"
xcopy /Y /I "%SRC%\app\proguard-rules.pro" "%DST%\app\proguard-rules.pro"

REM 复制源码
xcopy /Y /I "%SRC%\app\src\main\java\com\pauselab\elder" "%DST%\app\src\main\java\com\pauselab\family\"

REM 改 package 声明(用 powershell 替换 com.pauselab.elder -> com.pauselab.family)
powershell -Command "Get-ChildItem -Path '%DST%\app\src\main\java\com\pauselab\family' -Recurse -Filter *.kt | ForEach-Object { (Get-Content $_.FullName) -replace 'com\.pauselab\.elder', 'com.pauselab.family' -replace 'PauseLabApp', 'FamilyApp' -replace 'MainActivity', 'FamilyMainActivity' | Set-Content $_.FullName }"

REM 删除家人端不需要的源码(只保留登录 + 简单列表)
del /Q "%DST%\app\src\main\java\com\pauselab\family\ui\screens\Screens.kt"
del /Q "%DST%\app\src\main\java\com\pauselab\family\viewmodel\MainViewModel.kt"

echo.
echo [OK] 家人端 Android 源码已生成到: %DST%
echo [NOTE] 接下来手动:
echo   1. 编写 FamilyMainActivity + FamilyScreens.kt(家人端专用界面,见 README)
echo   2. 删不需要的家人端 ui/theme 文件里的 PauseLab 引用
echo   3. 跑 build_apk.bat 构建 release APK
endlocal
