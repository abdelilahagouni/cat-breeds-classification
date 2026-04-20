@echo off
SETLOCAL EnableDelayedExpansion

:: --- CONFIGURATION ---
SET IMAGE_NAME=pet_ai_app:latest
SET CONTAINER_NAME=pet_research_portal
SET PORT=5000

echo ============================================================
echo      PET AI: PERMANENT NIGHT RESEARCH SUITE (2026)
echo ============================================================
echo.

:: 1. Check for Docker
docker --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Docker is not installed or not running.
    echo Please install Docker Desktop for Windows and try again.
    pause
    exit /b
)

echo [1/3] INITIALIZING DOCKER VIRTUALIZATION...
docker-compose down --remove-orphans >nul 2>&1

echo [2/3] BUILDING NEURAL INFRASTRUCTURE (This may take a few minutes)...
:: Using docker-compose to handle the build and bridge network
docker-compose up --build -d

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Build failed. Please check your internet connection.
    pause
    exit /b
)

echo [3/3] FINALIZING RESEARCH ENVIRONMENT...
echo.
echo [SUCCESS] PLATFORM IS NOW OPERATIONAL.
echo Access URL: http://localhost:%PORT%
echo.

:: 2. Wait for startup
echo Waiting for system health check...
:wait_loop
timeout /t 2 >nul
docker inspect -f {{.State.Health.Status}} pet_ai_db 2>nul | findstr "healthy" >nul
if %errorlevel% neq 0 (
    set /p "temp=." <nul
    goto wait_loop
)

echo.
echo [HEALTHY] Neural database connected.
echo.

:: 3. Open Browser
echo LAUNCHING RESEARCH PORTAL...
start http://localhost:%PORT%

echo.
echo Keep this window open while researching. 
echo To stop the portal, press Ctrl+C or close this window.
echo.

:: Follow logs
docker-compose logs -f
pause
