# Turn on the nightly encrypted database backup (.github/workflows/backup.yml). Run it once, yourself:
#
#   .\scripts\setup_backups.ps1 -Project my-project
#
# It copies the database address from Google Secret Manager to a GitHub secret, makes a random passphrase,
# keeps that in both places (without it the backups cannot be opened), and starts a first backup.
# No value is shown or left on disk. Needs gcloud and gh, both signed in.
param(
    [Parameter(Mandatory = $true)][string]$Project,
    [string]$Repo = "tsharan17/The-Green-Computer"
)
$ErrorActionPreference = "Stop"
$gh = Get-Command gh -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -First 1
if (-not $gh) { $gh = Join-Path $env:ProgramFiles "GitHub CLI\gh.exe" }

$url = gcloud secrets versions access latest --secret GC_DB_URL --project $Project
if ($LASTEXITCODE -ne 0 -or -not $url) { throw "Cannot read GC_DB_URL from Secret Manager." }
# pg_dump wants the plain scheme and Neon's direct address, not the pooled one.
$url = ($url -replace '^postgres(ql)?(\+\w+)?://', 'postgresql://') -replace '-pooler\.', '.'

$found = gcloud secrets list --project $Project --filter "name~/BACKUP_PASSPHRASE$" --format "value(name)"
if ($LASTEXITCODE -ne 0) { throw "Cannot list the secrets in Secret Manager." }
if ($found) {
    $pass = gcloud secrets versions access latest --secret BACKUP_PASSPHRASE --project $Project
    if ($LASTEXITCODE -ne 0 -or -not $pass) { throw "Cannot read BACKUP_PASSPHRASE from Secret Manager." }
} else {
    $bytes = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $pass = -join ($bytes | ForEach-Object { $_.ToString("x2") })
    $file = [IO.Path]::GetTempFileName()
    try {
        [IO.File]::WriteAllText($file, $pass)
        gcloud secrets create BACKUP_PASSPHRASE --project $Project --replication-policy automatic --data-file $file
        if ($LASTEXITCODE -ne 0) { throw "Cannot save the passphrase in Secret Manager." }
    } finally { Remove-Item $file }
}

& $gh secret set NEON_BACKUP_URL --repo $Repo --body $url
if ($LASTEXITCODE -ne 0) { throw "Cannot save NEON_BACKUP_URL on GitHub." }
& $gh secret set BACKUP_PASSPHRASE --repo $Repo --body $pass
if ($LASTEXITCODE -ne 0) { throw "Cannot save BACKUP_PASSPHRASE on GitHub." }
& $gh workflow run backup.yml --repo $Repo
if ($LASTEXITCODE -ne 0) { throw "The secrets are saved, but the first backup did not start." }
Write-Output "Done. The first backup is running: https://github.com/$Repo/actions/workflows/backup.yml"
