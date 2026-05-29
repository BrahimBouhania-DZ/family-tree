Set oWS = WScript.CreateObject("WScript.Shell")
sLinkFile = oWS.ExpandEnvironmentStrings("%USERPROFILE%") & "\Desktop\تطبيق سُلالة.lnk"
Set oLink = oWS.CreateShortcut(sLinkFile)

' Get current directory path
Dim fso
Set fso = CreateObject("Scripting.FileSystemObject")
currentDir = fso.GetAbsolutePathName(".")

oLink.TargetPath = currentDir & "\start_family_tree.bat"
oLink.WorkingDirectory = currentDir
oLink.Description = "تشغيل شجرة العائلة"
oLink.IconLocation = "shell32.dll, 41"
oLink.Save
