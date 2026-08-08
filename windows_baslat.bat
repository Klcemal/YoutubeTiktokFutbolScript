@echo off
chcp 65001 >nul
cls

echo ============================================================
echo       CANLI YAYIN OY SISTEMI - PLATFORM SECIMI
echo ============================================================
echo.
echo  [1] TikTok Live
echo  [2] YouTube Live
echo.
echo ============================================================
set /p PLATFORM_SECIM="Platform secin (1 veya 2): "

echo.
echo [*] Python bagimliliklari kontrol ediliyor...
pip install -r requirements.txt >nul 2>&1

if "%PLATFORM_SECIM%"=="1" goto TIKTOK
if "%PLATFORM_SECIM%"=="2" goto YOUTUBE

echo [!] Gecersiz secim. Lutfen 1 veya 2 girin.
pause
exit /b

:: ============================================================
:: TIKTOK
:: ============================================================
:TIKTOK
echo.
echo ============================================================
echo              TIKTOK LIVE MODU
echo ============================================================
echo.
set /p TIKTOK_USERNAME="TikTok Kullanici Adini girin (Orn: @kullaniciadi): "

if "%TIKTOK_USERNAME%"=="" (
    echo [*] Kullanici adi girilmedi, varsayilan kullanilacak.
    python app.py
) else (
    set TIKTOK_USERNAME=%TIKTOK_USERNAME%
    echo [*] TikTok modu baslatiliyor: %TIKTOK_USERNAME%
    python app.py
)
goto END

:: ============================================================
:: YOUTUBE
:: ============================================================
:YOUTUBE
echo.
echo ============================================================
echo              YOUTUBE LIVE MODU
echo ============================================================
echo.
echo YouTube Live Chat icin sadece Video ID yeterli, API key gerekmez!
echo Video ID: YouTube yayin linkindeki ?v= sonrasindaki kisim
echo Ornek: https://www.youtube.com/watch?v=ABC123DEF456
echo        Video ID = ABC123DEF456
echo.
set /p YOUTUBE_VIDEO_ID="YouTube Video ID girin: "

if "%YOUTUBE_VIDEO_ID%"=="" (
    echo [!] Video ID girilmedi! Cikiliyor.
    pause
    exit /b
)

set YOUTUBE_VIDEO_ID=%YOUTUBE_VIDEO_ID%

echo.
echo [*] YouTube modu baslatiliyor...
echo [*] Video ID: %YOUTUBE_VIDEO_ID%
python app_youtube.py
goto END

:: ============================================================
:END
echo.
pause
