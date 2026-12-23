# Télécharge PresentMon (Intel, licence MIT) dans presentmon\ s'il n'y est pas déjà : il est livré avec Jauge
# pour la page « Mesure ». Version figée : on la change ici, en connaissance de cause.
$tag = "v2.6.0"
$root = Split-Path -Parent $PSScriptRoot
$dir = Join-Path $root "presentmon"
if (Get-ChildItem "$dir\PresentMon*.exe" -ErrorAction SilentlyContinue) { Write-Host "PresentMon déjà là"; return }
New-Item -ItemType Directory -Force $dir | Out-Null
$headers = @{ "User-Agent" = "jauge-build" }
if ($env:GH_TOKEN) { $headers["Authorization"] = "Bearer $env:GH_TOKEN" }
$api = "https://api.github.com/repos/GameTechDev/PresentMon"
$rel = Invoke-RestMethod "$api/releases/tags/$tag" -Headers $headers
# l'outil en ligne de commande (pas l'appli avec fenêtre, fournie en .msi)
$asset = $rel.assets | Where-Object { $_.name -match '^PresentMon-[0-9.]+-x64\.exe$' } | Select-Object -First 1
if (-not $asset) { throw "PresentMon $tag : exécutable x64 introuvable dans la publication" }
Invoke-WebRequest $asset.browser_download_url -OutFile (Join-Path $dir $asset.name) -Headers @{ "User-Agent" = "jauge-build" }
if ($asset.digest -and $asset.digest.StartsWith("sha256:")) {
    $got = (Get-FileHash (Join-Path $dir $asset.name) -Algorithm SHA256).Hash.ToLower()
    if ($got -ne $asset.digest.Substring(7)) { throw "PresentMon : empreinte différente, téléchargement abîmé" }
}
$lic = Invoke-RestMethod "$api/license" -Headers $headers
[IO.File]::WriteAllBytes((Join-Path $dir "LICENSE-PresentMon.txt"), [Convert]::FromBase64String($lic.content))
Write-Host "PresentMon $tag : $($asset.name)"
