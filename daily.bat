@echo off
cd /d "%~dp0"
py tiktok_to_youtube.py post >> log.txt 2>&1
