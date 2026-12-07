@echo off
chcp 65001 > nul
title PTT MacShop 行情分析 - 日常快速更新 (近3天狀態)

:: 切換至 bat 檔所在目錄
cd /d "%~dp0"

echo ============================================================
echo   PTT MacShop 二手行情分析系統 - 日常快速更新
echo   (抓取今日最新售盤 + 回查近 30 天未售出文章留言/編輯狀態)
echo ============================================================
echo.

python run.py --refresh-days 30

pause
