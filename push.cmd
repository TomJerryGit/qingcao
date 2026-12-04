@echo off
rem One-click commit and push from any directory.
rem Usage: push.cmd -m "message" [-b body] [-y] [--tag or --retag] [--dry-run]
python "%~dp0tools\push_release.py" %*
exit /b %ERRORLEVEL%
