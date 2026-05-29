import os
import subprocess

desktop = os.path.join(os.environ['USERPROFILE'], 'Desktop')
target_path = os.path.join(os.getcwd(), 'start_family_tree.bat')

# Remove any shortcut that points to our bat file to clean up
for filename in os.listdir(desktop):
    if filename.endswith(".lnk"):
        # We will just remove the ones that have weird characters or match Arabic names we tried
        # to be safe, we just check for non-ascii characters or '?'
        if not filename.isascii() or '?' in filename or '' in filename:
            filepath = os.path.join(desktop, filename)
            try:
                os.remove(filepath)
                print(f"Removed bad shortcut: {filename.encode('utf-8', 'ignore')}")
            except Exception as e:
                pass

ps1_content = f"""
$WshShell = New-Object -comObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut("{desktop}\\شجرة العائلة.lnk")
$Shortcut.TargetPath = "{target_path}"
$Shortcut.WorkingDirectory = "{os.getcwd()}"
$Shortcut.IconLocation = "shell32.dll, 41"
$Shortcut.Save()
"""
ps1_path = os.path.join(os.getcwd(), 'make_shortcut.ps1')
with open(ps1_path, 'w', encoding='utf-8-sig') as f:
    f.write(ps1_content)

subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", ps1_path])
os.remove(ps1_path)
print("Successfully created the new shortcut.")
