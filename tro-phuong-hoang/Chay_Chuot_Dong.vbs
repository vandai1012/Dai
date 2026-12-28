Option Explicit

Function FindBestPythonInParent(fso, parentDir)
    Dim bestPath, bestName, folder, subFolder, candidate
    bestPath = ""
    bestName = ""
    If Not fso.FolderExists(parentDir) Then
        FindBestPythonInParent = ""
        Exit Function
    End If
    On Error Resume Next
    Set folder = fso.GetFolder(parentDir)
    For Each subFolder In folder.SubFolders
        If LCase(Left(subFolder.Name, 6)) = "python" Then
            candidate = fso.BuildPath(subFolder.Path, "pythonw.exe")
            If fso.FileExists(candidate) Then
                If UCase(subFolder.Name) > UCase(bestName) Then
                    bestName = subFolder.Name
                    bestPath = candidate
                End If
            End If
        End If
    Next
    On Error GoTo 0
    FindBestPythonInParent = bestPath
End Function

Function FindPythonW(fso, shell)
    Dim localApp, progFiles, progFiles64, sysRoot, pathEnv, dirs, dirItem, candidate, found

    localApp = shell.ExpandEnvironmentStrings("%LOCALAPPDATA%")
    found = FindBestPythonInParent(fso, fso.BuildPath(localApp, "Programs\Python"))
    If found <> "" Then
        FindPythonW = found
        Exit Function
    End If

    progFiles = shell.ExpandEnvironmentStrings("%ProgramFiles%")
    found = FindBestPythonInParent(fso, progFiles)
    If found <> "" Then
        FindPythonW = found
        Exit Function
    End If

    progFiles64 = shell.ExpandEnvironmentStrings("%ProgramW6432%")
    If progFiles64 <> "" And progFiles64 <> "%ProgramW6432%" Then
        found = FindBestPythonInParent(fso, progFiles64)
        If found <> "" Then
            FindPythonW = found
            Exit Function
        End If
    End If

    found = FindBestPythonInParent(fso, "C:\")
    If found <> "" Then
        FindPythonW = found
        Exit Function
    End If

    pathEnv = shell.ExpandEnvironmentStrings("%PATH%")
    dirs = Split(pathEnv, ";")
    For Each dirItem In dirs
        dirItem = Trim(dirItem)
        If dirItem <> "" Then
            If InStr(1, dirItem, "\WindowsApps", vbTextCompare) = 0 Then
                candidate = fso.BuildPath(dirItem, "pythonw.exe")
                If fso.FileExists(candidate) Then
                    FindPythonW = candidate
                    Exit Function
                End If
            End If
        End If
    Next

    candidate = fso.BuildPath(localApp, "Programs\Python\Launcher\pyw.exe")
    If fso.FileExists(candidate) Then
        FindPythonW = candidate
        Exit Function
    End If

    sysRoot = shell.ExpandEnvironmentStrings("%SystemRoot%")
    candidate = fso.BuildPath(sysRoot, "pyw.exe")
    If fso.FileExists(candidate) Then
        FindPythonW = candidate
        Exit Function
    End If

    FindPythonW = "pythonw.exe"
End Function

Dim fso, shell, scriptDir, mainPy, pythonw, extraArgs, i, arg
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
mainPy = fso.BuildPath(scriptDir, "app\main.py")

If Not fso.FileExists(mainPy) Then
    WScript.Quit 1
End If

pythonw = FindPythonW(fso, shell)

extraArgs = ""
For i = 0 To WScript.Arguments.Count - 1
    arg = WScript.Arguments(i)
    extraArgs = extraArgs & " """ & arg & """"
Next

shell.CurrentDirectory = scriptDir
shell.Run """" & pythonw & """ """ & mainPy & """" & extraArgs, 0, False
