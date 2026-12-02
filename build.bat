@echo off
echo === Compilando AplicativoTIC con PyInstaller ===
cd cliente.tic
pyinstaller --noconfirm AplicativoTIC.spec
if errorlevel 1 (
  echo La compilacion fallo. El instalador no se genero.
  cd ..
  pause
  exit /b 1
)
cd ..

echo === Generando instalador con Inno Setup ===
"C:\Users\JOAN ESTIVEN BERRIO\AppData\Local\Programs\Inno Setup 6\ISCC.exe" setup.iss
if errorlevel 1 (
  echo Inno Setup no pudo armar el instalador.
  pause
  exit /b 1
)

echo === Listo. El instalador esta en: Output\InstaladorTIC.exe ===
pause
