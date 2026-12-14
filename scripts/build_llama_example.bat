@echo off
REM Configure and build the mtmd positions example in the moved llama.cpp repo.
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1

set ROOT=D:\MY_WORK\GGUF
set CMAKE=%ROOT%\.venv\Scripts\cmake.exe
set NINJA=%ROOT%\.venv\Scripts\ninja.exe
set SRC=%ROOT%\REPO\llama.cpp
set BLD=%SRC%\build-win

"%CMAKE%" -S "%SRC%" -B "%BLD%" -G Ninja ^
  -DCMAKE_MAKE_PROGRAM="%NINJA%" ^
  -DCMAKE_BUILD_TYPE=Release ^
  -DGGML_VULKAN=OFF -DGGML_CUDA=OFF ^
  -DLLAMA_BUILD_EXAMPLES=ON -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_SERVER=OFF ^
  -DLLAMA_CURL=OFF -DLLAMA_BUILD_TOOLS=ON
if errorlevel 1 exit /b 1

"%CMAKE%" --build "%BLD%" --target llama-mtmd-positions -j 6
if errorlevel 1 exit /b 1
echo BUILD_OK
