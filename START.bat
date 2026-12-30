@echo off
setlocal
cd /d "%~dp0"
title TikTok to YouTube
:menu
echo.
echo  1  Install (first time only)
echo  2  Get my TikTok videos
echo  3  Show what will be posted
echo  4  Upload ONE private test video
echo  5  Start posting
echo  6  Run by itself every day at 18:30
echo  7  Turn off the daily run
echo  8  Close
echo.
choice /c 12345678 /n /m "Press a number: "
set pick=%errorlevel%
if %pick%==1 goto install
if %pick%==2 (py tiktok_to_youtube.py get & goto menu)
if %pick%==3 (py tiktok_to_youtube.py list & goto menu)
if %pick%==4 (py tiktok_to_youtube.py test & goto menu)
if %pick%==5 (py tiktok_to_youtube.py post & goto menu)
if %pick%==6 (schtasks /Create /F /SC DAILY /ST 18:30 /TN "TikTok to YouTube" /TR "\"%~dp0daily.bat\"" & goto menu)
if %pick%==7 (schtasks /Delete /F /TN "TikTok to YouTube" & goto menu)
exit /b
:install
where py >nul 2>nul
if errorlevel 1 (
  winget install -e --id Python.Python.3.13
  echo.
  echo  Python was installed. Close this window, open START again and press 1 once more.
  pause
  exit /b
)
py -m pip install --upgrade -r requirements.txt
goto menu
