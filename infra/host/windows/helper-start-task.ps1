# SPDX-License-Identifier: Apache-2.0
#
# Registers (or with -Remove deletes) the scheduled task \bothy-host\computer-helper-start, through
# which the host service starts the computer helper again after its connection broke
# (docs/spec/27-computer-use.md 9.3, docs/decisions.d/FIX-CU-HELPER-CRASH.md). The MSI runs it as a
# deferred custom action of the system account when the feature ComputerHelper is installed or
# removed:
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File helper-start-task.ps1 -Helper <exe> -StartScript <ps1>
#   powershell -NoProfile -ExecutionPolicy Bypass -File helper-start-task.ps1 -Remove
#
# The task has no trigger and runs start-computer-helper.ps1 with the installed helper as the system
# account, the same start as the install's (a uiAccess token of the console session). Its security
# descriptor gives the system account and the administrators full access and the host service's
# account NT SERVICE\bothy-host read and execute: that account may run the fixed task, never change
# it, and never start anything else as the system account.
param(
    [string]$Helper,
    [string]$StartScript,
    [switch]$Remove
)

$ErrorActionPreference = 'Stop'
$folderName = '\bothy-host'
$taskName = 'computer-helper-start'

$service = New-Object -ComObject Schedule.Service
$service.Connect()
$root = $service.GetFolder('\')

if ($Remove) {
    try {
        $folder = $service.GetFolder($folderName)
        $folder.DeleteTask($taskName, 0)
        try { $root.DeleteFolder($folderName, 0) } catch { }  # only when it is empty
    } catch { }
    'helper-start-task: removed'
    exit 0
}

if (-not $Helper -or -not $StartScript) { throw 'helper-start-task: -Helper and -StartScript are required' }

try { $folder = $service.GetFolder($folderName) } catch { $folder = $root.CreateFolder($folderName, $null) }

# The SID of NT SERVICE\bothy-host, derived from the service name as Windows does (S-1-5-80 and the
# SHA-1 of the upper-case name in UTF-16LE as five little-endian numbers), so it does not depend on
# the service existing yet: a lookup of the name fails before InstallServices, which a first install
# and a major upgrade reach only after this action.
function Get-ServiceSid([string]$Name) {
    $sha = [System.Security.Cryptography.SHA1]::Create()
    $hash = $sha.ComputeHash([System.Text.Encoding]::Unicode.GetBytes($Name.ToUpperInvariant()))
    $parts = for ($i = 0; $i -lt 20; $i += 4) { [BitConverter]::ToUInt32($hash, $i) }
    'S-1-5-80-' + ($parts -join '-')
}
$sid = Get-ServiceSid 'bothy-host'
# FA full access; GRGX read and execute (the right to run the task).
$sddl = "D:P(A;;FA;;;SY)(A;;FA;;;BA)(A;;GRGX;;;$sid)"

$def = $service.NewTask(0)
$def.RegistrationInfo.Description = 'Starts the computer helper in the session of the person at the console (bothy-host).'
$def.Principal.UserId = 'S-1-5-18'
$def.Principal.LogonType = 5      # TASK_LOGON_SERVICE_ACCOUNT
$def.Principal.RunLevel = 1       # TASK_RUNLEVEL_HIGHEST
$def.Settings.MultipleInstances = 2   # TASK_INSTANCES_IGNORE_NEW
$def.Settings.ExecutionTimeLimit = 'PT2M'
$def.Settings.DisallowStartIfOnBatteries = $false
$def.Settings.StopIfGoingOnBatteries = $false
$def.Settings.StartWhenAvailable = $false
$action = $def.Actions.Create(0)  # TASK_ACTION_EXEC
$action.Path = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$action.Arguments = "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$StartScript`" -Helper `"$Helper`""
$action.WorkingDirectory = Split-Path -Parent $Helper

# 6 TASK_CREATE_OR_UPDATE; the account comes from the principal (system account).
$folder.RegisterTaskDefinition($taskName, $def, 6, 'SYSTEM', $null, 5, $sddl) | Out-Null
"helper-start-task: registered $folderName\$taskName"
exit 0
