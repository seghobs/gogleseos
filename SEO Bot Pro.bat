@echo off
title SEO Bot Pro
cd /d "%~dp0"
python launch.py
if errorlevel 1 (
    echo.
    echo Hata olustu! Python yuklu mu kontrol edin.
    echo https://python.org
    pause
)
