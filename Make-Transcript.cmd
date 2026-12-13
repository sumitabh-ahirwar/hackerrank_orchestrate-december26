@echo off
setlocal
cd /d "%~dp0" || exit /b 1
choice /C YN /M "Have you closed the contributing Codex chat and allowed it to finish saving"
if errorlevel 2 exit /b 1
if not errorlevel 1 exit /b 1
py -3.12 prepare_transcript.py --session-closed --review-only
if errorlevel 1 goto failed
echo Inspect log.txt and the staged JSONL under agent-trace\codex for completeness and private information.
choice /C YN /M "Have you reviewed these files and are they safe to package locally"
if errorlevel 2 exit /b 1
if not errorlevel 1 exit /b 1
py -3.12 prepare_transcript.py --session-closed
if errorlevel 1 goto failed
echo Verified "%CD%\chat_transcript.zip". Nothing uploaded.
pause
exit /b 0
:failed
echo Packaging stopped. Review the error above.
pause
exit /b 1
