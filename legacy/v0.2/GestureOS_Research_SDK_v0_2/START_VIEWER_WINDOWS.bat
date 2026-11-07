@echo off
setlocal
cd /d "%~dp0"
TITLE Gesture OS Hand Lab v0.2
if not exist ".venv\Scripts\python.exe" (
  echo Creating isolated Python environment...
  py -3 -m venv .venv
  if errorlevel 1 (
    echo Could not start Python. Install Python from https://www.python.org/downloads/windows/
    pause
    exit /b 1
  )
)
if not exist ".venv\.gestureos_viewer_ready_v02" (
  echo Installing Gesture OS dependencies for v0.2...
  ".venv\Scripts\python.exe" -m pip install -e ".[viewer,test]"
  if errorlevel 1 (
    echo Dependency installation failed. Check your internet access and Python installation.
    pause
    exit /b 1
  )
  echo ready>".venv\.gestureos_viewer_ready_v02"
)
echo Launching Gesture OS Hand Lab...
".venv\Scripts\python.exe" -m gesture_os.viewer
if errorlevel 1 (
  echo Viewer closed with an error. Review any error text above.
  pause
)
endlocal
