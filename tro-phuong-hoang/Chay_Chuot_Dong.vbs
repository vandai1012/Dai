Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
mainPy = fso.BuildPath(scriptDir, "app\main.py")
shell.CurrentDirectory = scriptDir
shell.Run "pythonw.exe """ & mainPy & """", 0, False
