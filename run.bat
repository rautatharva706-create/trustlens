@echo off
REM TrustLens automation for Windows 11 (IBM Course 6)
cd /d "%~dp0"
where python >nul 2>nul || (echo Python 3.10+ is required & exit /b 1)
if not exist venv python -m venv venv
call venv\Scripts\activate
pip install -q -r requirements.txt || goto :fail
echo == pytest ==
python -m pytest -v || goto :fail
echo == behave ==
python -m behave || goto :fail
echo == bandit ==
bandit -q -r . -ll -x .\venv,.\tests || goto :fail
echo == flake8 ==
flake8 . || goto :fail
echo == starting TrustLens at http://127.0.0.1:5000 ==
python app.py
exit /b 0
:fail
echo A check failed. Fix the issue above, then run again.
exit /b 1
