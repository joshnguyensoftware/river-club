# River Club for Windows:  irm https://joshnguyensoftware.github.io/river-club/get.ps1 | iex
# Installs for the current user, without administrator rights. Brings its own
# private copy of Python, so nothing else has to be installed first.

# Everything lives in one block, so a download cut off halfway runs nothing.
# No "exit": this runs inside the window the player typed into.
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'  # the progress bar makes downloads crawl

    $base = 'https://joshnguyensoftware.github.io/river-club'
    $pythonVersion = '3.14.11'
    # SHA-256 of python.org's embeddable packages for that version.
    $pythonHashes = @{
        'amd64' = '52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964'
        'arm64' = 'e3468b4af2bec7dd6390a271f347213b1a18658b0bf33a9d2b73554a2fba536e'
    }

    function Get-Verified($url, $file, $sha256) {
        Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $file
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash -ne $sha256) {
            throw "A download did not match its checksum: $url. Try again in a few minutes."
        }
    }

    $temp = $null
    try {
        if (-not $env:LOCALAPPDATA) { throw 'This installer is for Windows. On Linux or macOS use get.sh.' }
        if ([Environment]::OSVersion.Version.Major -lt 10) { throw 'Windows 10 or newer is required.' }
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

        $machine = $env:PROCESSOR_ARCHITEW6432
        if (-not $machine) { $machine = $env:PROCESSOR_ARCHITECTURE }
        if ($machine -eq 'AMD64') { $arch = 'amd64' }
        elseif ($machine -eq 'ARM64') { $arch = 'arm64' }
        else { throw '64-bit Windows is required.' }

        $root = Join-Path $env:LOCALAPPDATA 'Programs\RiverClub'
        $pythonDir = Join-Path $root "python-$pythonVersion"
        $python = Join-Path $pythonDir 'python.exe'
        $game = Join-Path $root 'river-club.pyz'
        $temp = Join-Path $root ('download-' + [Guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Force -Path $temp | Out-Null

        if (-not (Test-Path -LiteralPath $python)) {
            Write-Host 'Downloading Python (about 13 MB, from python.org)...'
            $zip = Join-Path $temp 'python.zip'
            Get-Verified "https://www.python.org/ftp/python/$pythonVersion/python-$pythonVersion-embed-$arch.zip" $zip $pythonHashes[$arch]
            $unpacked = Join-Path $temp 'python'
            Expand-Archive -LiteralPath $zip -DestinationPath $unpacked -Force
            if (Test-Path -LiteralPath $pythonDir) { Remove-Item -LiteralPath $pythonDir -Recurse -Force }
            Move-Item -LiteralPath $unpacked -Destination $pythonDir
        }

        Write-Host 'Downloading River Club...'
        $manifestFile = Join-Path $temp 'latest.json'
        Invoke-WebRequest -UseBasicParsing -Uri "$base/latest.json" -OutFile $manifestFile
        $manifest = Get-Content -Raw -LiteralPath $manifestFile | ConvertFrom-Json
        $download = Join-Path $temp 'river-club.pyz'
        Get-Verified "$base/river-club" $download $manifest.sha256
        try { Move-Item -LiteralPath $download -Destination $game -Force }
        catch { throw 'Could not replace the game. Close River Club and run this again.' }
        Invoke-WebRequest -UseBasicParsing -Uri "$base/river-club.ico" -OutFile (Join-Path $root 'river-club.ico')

        # So that typing "river-club" works in a new terminal.
        Set-Content -LiteralPath (Join-Path $root 'river-club.cmd') -Encoding ascii -Value "@`"%~dp0python-$pythonVersion\python.exe`" `"%~dp0river-club.pyz`" %*"

        Set-Content -LiteralPath (Join-Path $root 'uninstall.ps1') -Encoding ascii -Value @'
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
if ($root -ne (Join-Path $env:LOCALAPPDATA 'Programs\RiverClub')) { throw "Unexpected folder: $root" }
# Stop before changing anything: a running game keeps its files locked.
if (Get-Process python -ErrorAction SilentlyContinue | Where-Object { "$($_.Path)".StartsWith("$root\", [StringComparison]::OrdinalIgnoreCase) }) {
    Read-Host 'Close River Club, then uninstall again. Press Enter' | Out-Null
    return
}
foreach ($folder in 'Programs', 'Desktop') {
    $link = Join-Path ([Environment]::GetFolderPath($folder)) 'River Club.lnk'
    if (Test-Path -LiteralPath $link) { Remove-Item -LiteralPath $link -Force }
}
$key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
$path = [string]$key.GetValue('Path', '', 'DoNotExpandEnvironmentNames')
$parts = $path -split ';' | Where-Object { $_ -and $_ -ne $root }
$key.SetValue('Path', ($parts -join ';'), 'ExpandString')
$key.Close()
Remove-Item -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\RiverClub' -Recurse -Force -ErrorAction SilentlyContinue
Set-Location $env:TEMP
Remove-Item -LiteralPath $root -Recurse -Force
Write-Host 'River Club was removed.'
'@

        $key = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Environment')
        $path = [string]$key.GetValue('Path', '', 'DoNotExpandEnvironmentNames')
        if (($path -split ';') -notcontains $root) {
            $key.SetValue('Path', ((@($path.TrimEnd(';'), $root) | Where-Object { $_ }) -join ';'), 'ExpandString')
            # Setting and removing a variable tells Windows to reload the environment.
            [Environment]::SetEnvironmentVariable('RIVER_CLUB_SETUP', '1', 'User')
            [Environment]::SetEnvironmentVariable('RIVER_CLUB_SETUP', $null, 'User')
        }
        $key.Close()
        if (($env:Path -split ';') -notcontains $root) { $env:Path = "$env:Path;$root" }

        # The game is installed. Shortcuts are extras: warn, but don't fail.
        foreach ($folder in 'Programs', 'Desktop') {
            try {
                $shell = New-Object -ComObject WScript.Shell
                $link = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath($folder)) 'River Club.lnk'))
                $link.TargetPath = $python
                $link.Arguments = "`"$game`""
                $link.WorkingDirectory = $root
                $link.Description = 'River Club poker'
                $link.WindowStyle = 3  # maximized, so the whole table fits
                try { $link.IconLocation = (Join-Path $root 'river-club.ico') + ',0' }
                catch { Write-Verbose 'Keeping the default icon.' }
                $link.Save()
            } catch {
                Write-Warning "Could not create the $folder shortcut: $_"
            }
        }

        try {
            $entry = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\RiverClub'
            New-Item -Path $entry -Force | Out-Null
            $values = @{
                DisplayName = 'River Club'
                DisplayIcon = (Join-Path $root 'river-club.ico')
                InstallLocation = $root
                UninstallString = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$root\uninstall.ps1`""
            }
            foreach ($name in $values.Keys) { Set-ItemProperty -Path $entry -Name $name -Value $values[$name] }
        } catch {
            Write-Warning "Could not add River Club to Installed apps: $_"
        }

        Write-Host ''
        Write-Host "Installed River Club $($manifest.version)." -ForegroundColor Green
        Write-Host 'Start it from the Start menu or the desktop, or type: river-club'
    }
    catch {
        Write-Host "River Club: install failed. $_" -ForegroundColor Red
    }
    finally {
        if ($temp -and (Test-Path -LiteralPath $temp)) {
            Remove-Item -LiteralPath $temp -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}
