param([Parameter(ValueFromRemainingArguments = $true)][string[]]$FrontendArgs = @('dev:preview'))
$projectRoot = Split-Path -Parent $PSScriptRoot
$originalPath = $env:Path
$previousErrorPreference = $ErrorActionPreference
$managerExit = 1
try {
    $ErrorActionPreference = 'Stop'
    $localNode = Join-Path $projectRoot '.tools/node-v26.13.1-win-x64/node.exe'
    if (Test-Path -LiteralPath $localNode) { $env:Path = (Split-Path -Parent $localNode) + ';' + $env:Path }
    $nodeVersion = (& node -p 'process.versions.node')
    if ([version]$nodeVersion -lt [version]'26.13.1' -or [version]$nodeVersion -ge [version]'27.0.0') { throw 'Use Node 26.13.1 LTS (see frontend/.node-version).' }
    $manager = Join-Path $projectRoot '.tools/pm/node_modules/.bin/pnpm.cmd'
    if (!(Test-Path -LiteralPath $manager)) { $manager = (Get-Command pnpm -ErrorAction Stop).Source }
    # pnpm writes normal progress to stderr. Its exit code determines success.
    $ErrorActionPreference = 'Continue'
    & $manager --dir (Join-Path $projectRoot 'frontend') @FrontendArgs
    $managerExit = $LASTEXITCODE
} finally {
    $ErrorActionPreference = $previousErrorPreference
    $env:Path = $originalPath
}
exit $managerExit
