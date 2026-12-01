@echo off
rem Launcher: jalankan Proxy Hunter dari mana saja tanpa cd.
cd /d "%~dp0"
py -m proxy_hunter %*
