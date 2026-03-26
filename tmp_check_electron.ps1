$procs = Get-CimInstance -ClassName Win32_Process
$procs | Where-Object { $_.Name -eq 'electron.exe' } | Select-Object ProcessId,Name,CommandLine
