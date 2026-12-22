Set shell = CreateObject("WScript.Shell")
scriptPath = "D:\programacionprueba\edicionprueba\launcher\start_deysing_pro.ps1"
cmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File """ & scriptPath & """"
shell.Run cmd, 0, False
