# Build and deploy The Green Computer to Cloud Run. First-time setup: docs/deploy.md, "Google Cloud Run".
#
#   deploy\cloudrun\deploy.ps1 -Project my-project
#   deploy\cloudrun\deploy.ps1 -Project my-project -PublicUrl https://www.example.com
param(
    [Parameter(Mandatory = $true)][string]$Project,
    [string]$Region = "us-east4",
    [string]$Service = "the-green-computer",
    [string]$PublicUrl = ""
)
$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")

$number = gcloud projects describe $Project --format "value(projectNumber)"
if ($LASTEXITCODE -ne 0) { throw "Cannot read the project $Project." }
# With a domain of its own, the site answers only there: the run.app address is turned off.
$defaultUrl = if ($PublicUrl) { "--no-default-url" } else { "--default-url" }
if (-not $PublicUrl) { $PublicUrl = "https://$Service-$number.$Region.run.app" }
$sha = git -C $root rev-parse --short HEAD

$settings = Join-Path ([IO.Path]::GetTempPath()) "gc-cloudrun-env.yaml"
$lines = @(Get-Content (Join-Path $PSScriptRoot "env.yaml") -Encoding UTF8) + "GC_PUBLIC_URL: $PublicUrl" + "GC_GIT_SHA: `"$sha`""
[IO.File]::WriteAllLines($settings, [string[]]$lines)

$secrets = "GC_DB_URL", "GC_SECRET_KEY", "GC_AGENT_SIGNING_SECRET", "GC_BREVO_API_KEY", "GC_ADMIN_TOKEN"
$secretFlags = ($secrets | ForEach-Object { "${_}=${_}:latest" }) -join ","

# One copy at most: a confirmed custom device is held in the memory of the copy that confirmed it.
# This also caps the bill. Raise it only after that registry is read from the database.
gcloud run deploy $Service --source $root --project $Project --region $Region `
    --service-account "gc-run@$Project.iam.gserviceaccount.com" `
    --env-vars-file $settings --set-secrets $secretFlags `
    --cpu 1 --memory 2Gi --concurrency 40 --min-instances 0 --max-instances 1 --timeout 300 `
    --cpu-throttling --cpu-boost --allow-unauthenticated $defaultUrl
$failed = $LASTEXITCODE -ne 0
Remove-Item $settings
if ($failed) { throw "The deployment failed; the previous version keeps running." }
Write-Output "Deployed. Check $PublicUrl/api/v1/ready"
