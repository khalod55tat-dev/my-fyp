@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
set "VV="
if defined BS37_VIVADO set "VV=%BS37_VIVADO%"
if not defined VV if exist "C:\AMDDesignTools\2025.2\Vivado\bin\vivado.bat" set "VV=C:\AMDDesignTools\2025.2\Vivado\bin\vivado.bat"
for %%D in (AMD Xilinx) do if not defined VV if exist "C:\%%D\Vivado\2025.2\bin\vivado.bat" set "VV=C:\%%D\Vivado\2025.2\bin\vivado.bat"
if not defined VV if exist "%XILINX_VIVADO%\bin\vivado.bat" set "VV=%XILINX_VIVADO%\bin\vivado.bat"
if not defined VV for %%V in (vivado.bat) do set "VV=%%~$PATH:V"
if not exist "%VV%" goto missing
if not exist logs mkdir logs
set "TOKEN=build_%RANDOM%_%RANDOM%"
set "LOG=logs\%TOKEN%"
if exist "%LOG%.ok" goto collision
echo R4M K1 150 MHz via Clocking Wizard. This build never programs a board.
echo Log file %LOG%.log
call "%VV%" -mode batch -source tcl/batch.tcl -log "%LOG%.log" -journal "%LOG%.jou" -tclargs 150 %TOKEN%
set "TOOLRC=%ERRORLEVEL%"
if not "%TOOLRC%"=="0" goto failed
if not exist "%LOG%.ok" goto failed
findstr /x /c:"EXPORT_OK" "%LOG%.ok" >nul
if errorlevel 1 goto failed
type "%LOG%.ok"
echo Candidate exported. Review reports before board use.
set "RC=0"
goto done
:failed
echo BUILD FAILED - no confirmed candidate. See %LOG%.log and latest review folder.
set "RC=1"
goto done
:collision
echo Old run token found. Please launch again.
set "RC=1"
goto done
:missing
echo Set BS37_VIVADO to your vivado.bat or source R4M_150.tcl in a fresh Vivado session.
set "RC=2"
:done
popd
pause
exit /b %RC%
