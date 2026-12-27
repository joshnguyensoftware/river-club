@echo off
title River Club Setup
echo Setting up River Club...
echo.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol = 'Tls12'; irm 'https://joshnguyensoftware.github.io/river-club/get.ps1' | iex"
echo.
pause
