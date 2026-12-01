@echo off
setlocal
if not defined MAS_PWSH_EXE for /f "delims=" %%I in ('where.exe pwsh.exe 2^>nul') do if not defined MAS_PWSH_EXE set "MAS_PWSH_EXE=%%I"
if not defined MAS_PWSH_EXE if exist "%ProgramFiles%\PowerShell\7\pwsh.exe" set "MAS_PWSH_EXE=%ProgramFiles%\PowerShell\7\pwsh.exe"
if not defined MAS_PWSH_EXE (
  echo MAS Setup requires stable PowerShell 7 Core.
  pause
  exit /b 1
)
for %%I in ("%MAS_PWSH_EXE%") do if /i not "%%~nxI"=="pwsh.exe" exit /b 1
"%MAS_PWSH_EXE%" -NoLogo -NoProfile -WindowStyle Hidden -File "%~dp0Setup.ps1"
exit /b %ERRORLEVEL%
