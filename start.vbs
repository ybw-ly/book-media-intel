Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
base = fso.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = base
py = "C:\py\pythonw.exe"
If Not fso.FileExists(py) Then py = "pythonw.exe"
shell.Run """" & py & """ """ & base & "\server\app.py""", 0, False
