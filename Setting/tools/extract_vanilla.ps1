# Regenerasi SEMUA texture vanilla Minecraft dari jar game sendiri
# ke folder Assets/ (copyright Mojang; repo ini privat untuk konsumsi pemilik).
#
# Jalanin:  powershell -ExecutionPolicy Bypass -File Setting\tools\extract_vanilla.ps1
# Syarat: Minecraft Java Edition terinstall (jar di %APPDATA%\.minecraft\versions\<versi>\*.jar)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path (Split-Path $PSScriptRoot))
Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -AssemblyName System.Drawing

$versionsDir = "$env:APPDATA\.minecraft\versions"
$jar = Get-ChildItem $versionsDir -Recurse -Filter "*.jar" |
    Where-Object { $_.Name -notlike "*fabric*" -and $_.Name -notlike "*forge*" } |
    Sort-Object Length -Descending | Select-Object -First 1
if (-not $jar) { throw "jar Minecraft tidak ketemu di $versionsDir" }
Write-Output "JAR: $($jar.FullName)"
$z = [System.IO.Compression.ZipFile]::OpenRead($jar.FullName)

function Extract-Flat($prefix, $destDir) {
    New-Item -ItemType Directory -Force -Path $destDir | Out-Null
    $n = 0
    foreach ($e in $z.Entries) {
        if ($e.FullName -like "$prefix*.png") {
            [System.IO.Compression.ZipFileExtensions]::ExtractToFile($e, (Join-Path $destDir ([IO.Path]::GetFileName($e.FullName))), $true)
            $n++
        }
    }
    Write-Output "$destDir : $n file"
    return $n
}

# --- Block textures ---
$blockEntries = @($z.Entries | Where-Object { $_.FullName -like "assets/minecraft/textures/block/*.png" })
New-Item -ItemType Directory -Force -Path "Assets\Block\Texture" | Out-Null
foreach ($e in $blockEntries) {
    [System.IO.Compression.ZipFileExtensions]::ExtractToFile($e, (Join-Path "$pwd\Assets\Block\Texture" ([IO.Path]::GetFileName($e.FullName))), $true)
}
Write-Output "BLOCKS:$($blockEntries.Count)"

# --- Item textures (hanya PNG item, terpisah dari Block) ---
Extract-Flat "assets/minecraft/textures/item/" "$pwd\Assets\Item" | Out-Null

# --- Mob textures (kecuali player/ yang masuk Assets/Player/Skin) ---
New-Item -ItemType Directory -Force -Path "Assets\Mob\Texture" | Out-Null
$nm = 0
foreach ($e in $z.Entries) {
    if ($e.FullName -like "assets/minecraft/textures/entity/*.png") {
        $rel = $e.FullName.Substring("assets/minecraft/textures/entity/".Length)
        if ($rel -like "player/*") { continue }
        $parts = $rel -split "/"
        $parts[0] = ($parts[0] -split "_" | ForEach-Object { $_.Substring(0,1).ToUpper() + $_.Substring(1) }) -join ""
        $dest = Join-Path "$pwd\Assets\Mob\Texture" ($parts -join "\")
        New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
        [System.IO.Compression.ZipFileExtensions]::ExtractToFile($e, $dest, $true)
        $nm++
    }
}
Write-Output "MOB:$nm"

# --- Player Skins ---
New-Item -ItemType Directory -Force -Path "Assets\Player\Skin" | Out-Null
$ns = 0
foreach ($e in $z.Entries) {
    if ($e.FullName -match "entity/player/(wide|slim)/(\w+)\.png") {
        $model = $Matches[1]; $name = $Matches[2]
        if ($name -eq "steve" -and $model -eq "wide") { $out = "steve.png" }
        elseif ($name -eq "alex" -and $model -eq "slim") { $out = "alex.png" }
        else { $out = "$name-$model.png" }
        [System.IO.Compression.ZipFileExtensions]::ExtractToFile($e, (Join-Path "$pwd\Assets\Player\Skin" $out), $true)
        $ns++
    }
}
Write-Output "SKINS:$ns"

# --- Block Model & Blockstates JSON ---
$modelSets = @(
    @{ Prefix = "assets/minecraft/models/block/"; Dest = "Assets\Block\Model" },
    @{ Prefix = "assets/minecraft/blockstates/";  Dest = "Assets\Block\Model\blockstates" }
)
foreach ($set in $modelSets) {
    New-Item -ItemType Directory -Force -Path $set.Dest | Out-Null
    $n = 0
    foreach ($e in $z.Entries) {
        if ($e.FullName -like "$($set.Prefix)*.json") {
            $rel = $e.FullName.Substring($set.Prefix.Length)
            $dest = Join-Path "$pwd\$($set.Dest)" $rel
            New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
            [System.IO.Compression.ZipFileExtensions]::ExtractToFile($e, $dest, $true)
            $n++
        }
    }
    Write-Output "$($set.Dest) : $n json"
}

# --- Font vanilla (json + glyph png) ---
New-Item -ItemType Directory -Force -Path "Assets\Font" | Out-Null
$nf = 0
foreach ($e in $z.Entries) {
    if ($e.FullName -like "assets/minecraft/font/*.json") {
        $rel = $e.FullName.Substring("assets/minecraft/font/".Length)
        $dest = Join-Path "$pwd\Assets\Font" $rel
        New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
        [System.IO.Compression.ZipFileExtensions]::ExtractToFile($e, $dest, $true)
        $nf++
    } elseif ($e.FullName -like "assets/minecraft/textures/font/*.png") {
        $rel = $e.FullName.Substring("assets/minecraft/textures/font/".Length)
        $dest = Join-Path "$pwd\Assets\Font" $rel
        New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
        [System.IO.Compression.ZipFileExtensions]::ExtractToFile($e, $dest, $true)
        $nf++
    }
}
Write-Output "FONT:$nf"

# --- Particle ---
Extract-Flat "assets/minecraft/textures/particle/" "$pwd\Assets\Particle\Effects" | Out-Null

# --- Sky / Sun / Moon / Environment ---
New-Item -ItemType Directory -Force -Path "Assets\Sky\Sun", "Assets\Sky\Moon", "Assets\Sky\Environment" | Out-Null
$nsky = 0
foreach ($e in $z.Entries) {
    if ($e.FullName -like "assets/minecraft/textures/environment/*.png") {
        $rel = $e.FullName.Substring("assets/minecraft/textures/environment/".Length)
        if ($rel -eq "celestial/sun.png") {
            $dest = "$pwd\Assets\Sky\Sun\sun.png"
        } elseif ($rel -like "celestial/moon/*.png") {
            $dest = Join-Path "$pwd\Assets\Sky\Moon" ([IO.Path]::GetFileName($rel))
        } elseif ($rel -eq "celestial/end_flash.png") {
            $dest = "$pwd\Assets\Sky\Environment\end_flash.png"
        } else {
            $dest = Join-Path "$pwd\Assets\Sky\Environment" ([IO.Path]::GetFileName($rel))
        }
        [System.IO.Compression.ZipFileExtensions]::ExtractToFile($e, $dest, $true)
        $nsky++
    }
}
Write-Output "SKY:$nsky"

$z.Dispose()
try { python Setting\tools\sort_textures.py } catch { Write-Warning "sorter gagal (python tidak ada?)" }
try { python Setting\tools\build_asset_index.py } catch { Write-Warning "indexer gagal" }
Write-Output "DONE."
