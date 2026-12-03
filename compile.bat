@echo off
setlocal EnableExtensions

title Bluetooth gRPC Compiler

cd /d "%~dp0"

set "VENV_DIR=%CD%\.venv"
set "PYTHON=%VENV_DIR%\Scripts\python.exe"
set "GENERATED=proto/generated"

echo ==========================================
echo       Bluetooth Project Initializer
echo ==========================================

REM ==========================================
REM 1. Check system Python
REM ==========================================

echo.
echo [1/6] Checking system Python...

python --version

if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH!
    pause
    exit /b 1
)

REM ==========================================
REM 2. Create virtual environment
REM ==========================================

echo.
echo [2/6] Checking virtual environment...

if not exist "%PYTHON%" (
    echo Virtual environment not found.
    echo Creating .venv...

    python -m venv "%VENV_DIR%"

    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment!
        pause
        exit /b 1
    )
)

if not exist "%PYTHON%" (
    echo ERROR: Virtual environment initialization failed!
    pause
    exit /b 1
)

echo Virtual environment ready.

REM ==========================================
REM 3. Activate virtual environment
REM ==========================================

echo.
echo [3/6] Activating virtual environment...

call "%VENV_DIR%\Scripts\activate.bat"

if errorlevel 1 (
    echo ERROR: Failed to activate virtual environment!
    pause
    exit /b 1
)

python --version

REM ==========================================
REM 4. Install dependencies
REM ==========================================

echo.
echo [4/6] Installing dependencies...

python -m pip install --upgrade pip

if errorlevel 1 (
    echo ERROR: Failed to upgrade pip!
    pause
    exit /b 1
)

python -m pip install grpcio grpcio-tools protobuf

if errorlevel 1 (
    echo ERROR: Dependency installation failed!
    pause
    exit /b 1
)

echo.
echo Installed packages:

python -m pip show grpcio
python -m pip show grpcio-tools
python -m pip show protobuf

REM ==========================================
REM 5. Prepare Proto output directory
REM ==========================================

echo.
echo [5/6] Preparing Proto directory...

if not exist "proto" (
    echo ERROR: Proto directory not found!
    pause
    exit /b 1
)

if not exist "proto\generated" (
    mkdir "proto\generated"
)

if not exist "proto\generated\__init__.py" (
    type nul > "proto\generated\__init__.py"
)

if not exist "proto\__init__.py" (
    type nul > "proto\__init__.py"
)

REM ==========================================
REM 6. Compile Proto files
REM ==========================================

echo.
echo [6/6] Compiling Proto files...

python -m grpc_tools.protoc ^
    -I=proto ^
    --python_out=%GENERATED% ^
    --grpc_python_out=%GENERATED% ^
    agent.proto ^
    device.proto ^
    event.proto ^
    page.proto ^
    result.proto

if errorlevel 1 (
    echo ERROR: Proto compilation failed!
    pause
    exit /b 1
)

echo.
echo ==========================================
echo       Initialization Successful!
echo       Proto Compilation Successful!
echo ==========================================

echo.
echo Python environment:
echo %PYTHON%

echo.
pause

endlocal
