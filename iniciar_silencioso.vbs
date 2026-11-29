Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
strPath = fso.GetParentFolderName(WScript.ScriptFullName)
WshShell.CurrentDirectory = strPath

' Detecta automaticamente o pythonw.exe com dependencias instaladas (Python 3.13 / venv / PATH)
localAppData = WshShell.ExpandEnvironmentStrings("%LOCALAPPDATA%")
candidates = Array( _
    localAppData & "\Programs\Python\Python313\pythonw.exe", _
    strPath & "\.venv\Scripts\pythonw.exe", _
    "pythonw.exe" _
)

pythonPath = "pythonw.exe"
For Each cand In candidates
    If cand = "pythonw.exe" Or fso.FileExists(cand) Then
        pythonPath = cand
        Exit For
    End If
Next

' Executa o Supervisor 24/7 com auto-restart, lockfile anti-duplicidade e log em logs/supervisor.log
WshShell.Run """" & pythonPath & """ -m bot_99freelas supervisor", 0, False
