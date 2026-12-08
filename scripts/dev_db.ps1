param(
    [Parameter(Mandatory=$false)]
    [ValidateSet("start", "stop", "status")]
    [string]$Action = "start"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PgBin = "C:\Program Files\PostgreSQL\17\bin"
$DataDir = Join-Path $ProjectRoot ".pgdata"
$LogDir = Join-Path $ProjectRoot ".pglog"
$LogFile = Join-Path $LogDir "postgres.log"
$Port = 55432
$DbName = "blr_rent_finder"

if (-not (Test-Path "$PgBin\pg_ctl.exe")) {
    Write-Error "PostgreSQL 17 binaries not found at $PgBin. Use Docker Compose instead (`docker compose up -d db`)."
}

if ($Action -eq "start") {
    New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
    if (-not (Test-Path (Join-Path $DataDir "PG_VERSION"))) {
        Write-Host "Initializing isolated local PostgreSQL 17 cluster at $DataDir..."
        & "$PgBin\initdb.exe" -D $DataDir -U postgres -A trust --encoding=UTF8 --locale=C | Out-Null
    }

    & "$PgBin\pg_isready.exe" -h 127.0.0.1 -p $Port *> $null
    if ($LASTEXITCODE -ne 0) {
        $pidFile = Join-Path $DataDir "postmaster.pid"
        if (Test-Path $pidFile) {
            $oldPid = (Get-Content $pidFile -TotalCount 1).Trim()
            if ($oldPid -match '^\d+$' -and -not (Get-Process -Id ([int]$oldPid) -ErrorAction SilentlyContinue)) {
                Remove-Item -Force $pidFile
            }
        }
        Write-Host "Starting PostgreSQL 17 on 127.0.0.1:$Port..."
        Start-Process -WindowStyle Hidden -FilePath "$PgBin\postgres.exe" -ArgumentList @("-D", "`"$DataDir`"", "-p", "$Port", "-h", "127.0.0.1") -RedirectStandardOutput $LogFile -RedirectStandardError (Join-Path $LogDir "postgres_err.log") | Out-Null
        for ($i = 0; $i -lt 20; $i++) {
            Start-Sleep -Milliseconds 500
            & "$PgBin\pg_isready.exe" -h 127.0.0.1 -p $Port *> $null
            if ($LASTEXITCODE -eq 0) { break }
        }
    } else {
        Write-Host "PostgreSQL 17 is already running on 127.0.0.1:$Port."
    }

    foreach ($db in @($DbName, "${DbName}_test")) {
        $exists = & "$PgBin\psql.exe" -w -h 127.0.0.1 -p $Port -U postgres -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$db'"
        if (("$exists").Trim() -ne "1") {
            Write-Host "Creating database '$db'..."
            & "$PgBin\createdb.exe" -w -h 127.0.0.1 -p $Port -U postgres $db
        }
        Write-Host "Applying idempotent schema src/db/schema.sql to '$db'..."
        & "$PgBin\psql.exe" -w -h 127.0.0.1 -p $Port -U postgres -d $db -f (Join-Path $ProjectRoot "src\db\schema.sql") | Out-Null
    }
    Write-Host "Local databases ready at postgresql+psycopg://postgres@127.0.0.1:$Port/$DbName"
}
elseif ($Action -eq "stop") {
    if (Test-Path (Join-Path $DataDir "PG_VERSION")) {
        & "$PgBin\pg_ctl.exe" -D $DataDir stop -m fast
    }
}
elseif ($Action -eq "status") {
    & "$PgBin\pg_ctl.exe" -D $DataDir status
}
