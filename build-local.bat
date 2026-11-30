@echo off
setlocal EnableExtensions
cd /d "%~dp0" || exit /b 1

rem Temporary local Windows developer helper. Remove before upstream PR.
rem Prerequisites: Git, uv, Node.js 22+, npm. No Bash or rsync required.
set "DO_TEST=0"
set "DO_INSTALL=0"
set "DO_DEPS=0"

:args
if "%~1"=="" goto start
if /i "%~1"=="--test" (
  set "DO_TEST=1"
  shift
  goto args
)
if /i "%~1"=="--install" (
  set "DO_INSTALL=1"
  shift
  goto args
)
if /i "%~1"=="--deps" (
  set "DO_DEPS=1"
  shift
  goto args
)
if /i "%~1"=="--help" goto usage
echo Unknown option: %~1
goto usage_error

:start
where uv.exe >nul 2>&1 || (echo ERROR: uv is missing from PATH.& exit /b 1)
where node.exe >nul 2>&1 || (echo ERROR: Node.js 22 is required.& exit /b 1)
where npm.cmd >nul 2>&1 || (echo ERROR: npm is missing from PATH.& exit /b 1)
where git.exe >nul 2>&1 || (echo ERROR: Git is missing from PATH.& exit /b 1)
set "STEP=Update source from Git"
echo === %STEP% ===
git pull --ff-only || goto fail

set "STEP=Python dependencies"
echo === %STEP% ===
uv sync --locked --python 3.14 || goto fail

set "STEP=JavaScript dependencies"
if "%DO_DEPS%"=="1" goto npm_install
if not exist "node_modules\.package-lock.json" goto npm_install
rem Reinstall if the lockfile differs from the last successful npm ci.
if not exist "node_modules\.cad-local-lock" goto npm_install
fc /b package-lock.json node_modules\.cad-local-lock >nul 2>&1
if not errorlevel 1 goto bundle

:npm_install
echo === %STEP% ===
call npm ci || goto fail
copy /y package-lock.json node_modules\.cad-local-lock >nul || goto fail

:bundle
set "STEP=Bundle viewer and MCP app"
echo === %STEP% ===
node scripts/release/sync-version.mjs --check || goto fail
call npm run build:packages || goto fail
call npm --prefix apps/web run build || goto fail
call npm --prefix apps/mcp run build || goto fail
rem Copy only generated output; never delete project source.
uv run --no-sync python -c "from pathlib import Path; import shutil; r=Path('packages/cad/src/cad_server/_runtime'); v=r/'viewer'; m=r/'mcp'; s=Path('apps/web/dist'); a=Path('apps/mcp/dist'); names=('shell.html','app.js','THIRD_PARTY_LICENSES.txt'); assert all((s/n).is_file() for n in ('index.html','THIRD_PARTY_LICENSES.txt')); assert all((a/n).is_file() for n in names); shutil.rmtree(v) if v.exists() else None; shutil.rmtree(m) if m.exists() else None; shutil.copytree(s,v,ignore=shutil.ignore_patterns('*.map')); m.mkdir(parents=True,exist_ok=True); [shutil.copy2(a/n,m/n) for n in names]" || goto fail

:after_bundle
if "%DO_TEST%"=="0" goto install
set "STEP=Global policy tests"
echo === %STEP% ===
set "CAD_ENGINE_PORT=0"
set "CAD_ENGINE_STANDBY=0"
set "PYTHONFAULTHANDLER=1"
set "CAD_MCP_PRESENTATION="
set "PYTHONPATH=%CD%;%CD%\tests\python\global;%CD%\packages\cad\src;%PYTHONPATH%"
uv run --no-sync python -c "import os,sys,subprocess; from pathlib import Path; root=Path.cwd(); files=sorted(str(p) for p in (root/'tests/python/global').rglob('test*.py')); assert files, 'No global tests found'; sys.exit(subprocess.call([sys.executable,'scripts/test/unittest_files.py','--top',str(root),'--jobs',str(os.cpu_count() or 1),*files]))" || goto fail
set "STEP=JavaScript policy checks"
echo === %STEP% ===
node --test scripts/test/check-dependencies.test.mjs scripts/test/check-kit-boundaries.test.mjs scripts/test/check-ui-strings.test.mjs || goto fail
call npm run check:boundaries || goto fail
node scripts/test/check-ui-strings.mjs || goto fail
set "STEP=UI unit tests and type checks"
echo === %STEP% ===
set "UI_TEST_PASS=units"
call npm --prefix packages/ui run typecheck || goto fail
call npm --prefix packages/ui test || goto fail
set "UI_TEST_PASS="
set "STEP=Web tests and type checks"
echo === %STEP% ===
call npm --prefix apps/web run typecheck || goto fail
call npm --prefix apps/web test || goto fail

:install
if "%DO_INSTALL%"=="0" goto success
set "STEP=Install development plugin"
echo === %STEP% ===
uv run --no-sync python scripts/install/dev_install.py || goto fail
echo Restart the running CAD server if needed and start a new agent session.

:success
echo.
echo BUILD SUCCESSFUL.
exit /b 0

:fail
echo.
echo FAILED: %STEP%
exit /b 1

:usage_error
call :usage
exit /b 2

:usage
echo Usage: build-local.bat [--deps] [--test] [--install]
echo   --deps      Force npm ci again.
echo   --test      Run global, UI unit and web tests. No browser tests.
echo   --install   Install the development plugin into supported local agent apps.
echo Without options: pull latest source, sync dependencies and build viewer and MCP runtime.
exit /b 0
