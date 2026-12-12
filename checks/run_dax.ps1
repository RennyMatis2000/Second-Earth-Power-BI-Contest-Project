param(
    [Parameter(Mandatory = $true)] [string] $OutDir,
    [int] $Port
)

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$utf8NoBom = New-Object System.Text.UTF8Encoding $false

$bins = @(Get-AppxPackage *MicrosoftPowerBIDesktop* | ForEach-Object { Join-Path $_.InstallLocation 'bin' }) +
    @("$env:ProgramFiles\Microsoft Power BI Desktop\bin", "${env:ProgramFiles(x86)}\Microsoft Power BI Desktop\bin")
$adomd = @($bins | ForEach-Object { Join-Path $_ 'Microsoft.PowerBI.AdomdClient.dll' } | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf })
if (-not $adomd.Count) { throw 'Power BI Desktop is not installed: no ADOMD client in the Microsoft Store package or under Program Files.' }
[void][Reflection.Assembly]::LoadFrom($adomd[0])

if (-not $Port) {
    $engines = @(Get-Process msmdsrv -ErrorAction SilentlyContinue | Where-Object {
            $parentId = (Get-CimInstance Win32_Process -Filter "ProcessId=$($_.Id)").ParentProcessId
            (Get-Process -Id $parentId -ErrorAction SilentlyContinue).MainWindowTitle -eq 'SecondEarth'
        })
    if ($engines.Count -ne 1) {
        throw "Expected one Power BI Desktop window titled SecondEarth, found $($engines.Count). Open report/SecondEarth.pbip in a single Desktop window (closing any other copy), or pass -Port."
    }
    $ports = @(Get-NetTCPConnection -State Listen -OwningProcess $engines[0].Id | Select-Object -ExpandProperty LocalPort -Unique)
    if ($ports.Count -ne 1) { throw "The model engine listens on $($ports.Count) ports; pass -Port." }
    $Port = $ports[0]
}

$entries = @(Get-ChildItem -LiteralPath (Join-Path $root 'checks/numbers') -Filter '*.json' | Sort-Object Name | ForEach-Object { (Get-Content $_.FullName -Raw -Encoding UTF8 | ConvertFrom-Json).entries })
$OutDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutDir)
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$connection = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection "Data Source=localhost:$Port"
$connection.Open()
try {
    foreach ($entry in $entries) {
        $command = $connection.CreateCommand()
        $command.CommandText = Get-Content (Join-Path $root "checks/dax/$($entry.dax)") -Raw -Encoding UTF8
        $reader = $command.ExecuteReader()
        $rows = New-Object System.Collections.Generic.List[object]
        while ($reader.Read()) {
            $row = [ordered]@{}
            for ($i = 0; $i -lt $reader.FieldCount; $i++) {
                $value = if ($reader.IsDBNull($i)) { $null } else { $reader.GetValue($i) }
                if ($value -is [datetime]) { $value = $value.ToString('s') }
                $row[$reader.GetName($i)] = $value
            }
            $rows.Add([pscustomobject]$row)
        }
        $reader.Close()
        $target = Join-Path $OutDir "$($entry.id).json"
        [IO.File]::WriteAllText($target, (ConvertTo-Json -InputObject $rows.ToArray() -Depth 4), $utf8NoBom)
        Write-Output "$($entry.id): $($rows.Count) rows -> $target"
    }
}
finally {
    $connection.Close()
}
