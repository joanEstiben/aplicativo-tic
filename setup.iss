[Setup]
AppId={{8F4C2A91-6B17-4E3D-9A55-1C0E7B2D4F10}
AppName=Soporte TIC
AppVersion=1.0
AppPublisher=AmbIenTIC CSF
DefaultDirName={autopf}\Soporte TIC
DefaultGroupName=Soporte TIC
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=InstaladorTIC
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=cliente.tic\icono.ico
UninstallDisplayIcon={app}\AplicativoTIC.exe

[Files]
Source: "cliente.tic\dist\AplicativoTIC\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autodesktop}\Soporte TIC"; Filename: "{app}\AplicativoTIC.exe"
Name: "{autoprograms}\Soporte TIC"; Filename: "{app}\AplicativoTIC.exe"

[Run]
Filename: "{app}\AplicativoTIC.exe"; Description: "Abrir Soporte TIC ahora"; Flags: postinstall nowait skipifsilent

[Code]
function InitializeUninstall(): Boolean;
var
  Formulario: TSetupForm;
  Aviso: TNewStaticText;
  Clave: TPasswordEdit;
  Aceptar, Cancelar: TNewButton;
  Respuesta: Integer;
begin
  Result := False;
  Formulario := CreateCustomForm(ScaleX(420), ScaleY(170), False, True);
  try
    Formulario.Caption := 'Desinstalar Soporte TIC';
    Aviso := TNewStaticText.Create(Formulario);
    Aviso.Parent := Formulario;
    Aviso.Caption := 'Escribe la contraseña para quitar el programa de Windows.';
    Aviso.Left := ScaleX(16);
    Aviso.Top := ScaleY(16);
    Aviso.Width := Formulario.ClientWidth - ScaleX(32);
    Aviso.Height := ScaleY(36);
    Aviso.AutoSize := False;
    Clave := TPasswordEdit.Create(Formulario);
    Clave.Parent := Formulario;
    Clave.Left := ScaleX(16);
    Clave.Top := ScaleY(58);
    Clave.Width := Formulario.ClientWidth - ScaleX(32);
    Aceptar := TNewButton.Create(Formulario);
    Aceptar.Parent := Formulario;
    Aceptar.Caption := 'Desinstalar';
    Aceptar.ModalResult := mrOk;
    Aceptar.Default := True;
    Aceptar.Left := Formulario.ClientWidth - ScaleX(16 + 110 + 8 + 90);
    Aceptar.Top := Formulario.ClientHeight - ScaleY(36);
    Aceptar.Width := ScaleX(110);
    Aceptar.Height := ScaleY(26);
    Cancelar := TNewButton.Create(Formulario);
    Cancelar.Parent := Formulario;
    Cancelar.Caption := 'Cancelar';
    Cancelar.ModalResult := mrCancel;
    Cancelar.Cancel := True;
    Cancelar.Left := Formulario.ClientWidth - ScaleX(16 + 90);
    Cancelar.Top := Aceptar.Top;
    Cancelar.Width := ScaleX(90);
    Cancelar.Height := ScaleY(26);
    Formulario.ActiveControl := Clave;
    Respuesta := Formulario.ShowModal;
    Result := (Respuesta = mrOk) and (Clave.Text = '4826');
    if (Respuesta = mrOk) and (not Result) then
      MsgBox('Contraseña incorrecta. El programa sigue instalado.', mbError, MB_OK);
  finally
    Formulario.Free;
  end;
end;
