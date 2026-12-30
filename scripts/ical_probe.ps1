# Diagnose fuer TODO 261230-ical-zusagestatus (kein Teil der Integration).
# Ruft den persoenlichen FF-Agent-Kalender ab und gibt nur dessen Aufbau aus:
# Texte werden maskiert, Zugangsdaten werden weder ausgegeben noch gespeichert.
# Diese Datei bleibt reines ASCII (Windows PowerShell 5.1 liest sie sonst falsch).
param(
    # Nur zum Testen des Skripts: lokale .ics-Datei statt Abruf.
    [string]$Path
)

$ErrorActionPreference = 'Stop'

function Read-Secret([string]$Prompt) {
    $secure = Read-Host -Prompt $Prompt -AsSecureString
    return (New-Object System.Net.NetworkCredential('', $secure)).Password.Trim()
}

function Get-Masked([string]$Text) {
    $masked = $Text -creplace '\p{Lu}', 'A' -creplace '\p{Ll}', 'a' -replace '\d', '9'
    if ($masked.Length -gt 60) { $masked = $masked.Substring(0, 60) + '...' }
    return $masked
}

function Get-Age([string]$Value) {
    $formats = [string[]]@("yyyyMMdd'T'HHmmss'Z'", "yyyyMMdd'T'HHmmss", 'yyyyMMdd')
    $parsed = [datetime]::MinValue
    $style = [Globalization.DateTimeStyles]::None
    if ($Value.EndsWith('Z')) { $style = [Globalization.DateTimeStyles]::AdjustToUniversal }
    $ok = [datetime]::TryParseExact($Value, $formats, [Globalization.CultureInfo]::InvariantCulture, $style, [ref]$parsed)
    if (-not $ok) { return $null }
    $now = if ($Value.EndsWith('Z')) { [datetime]::UtcNow } else { [datetime]::Now }
    return [math]::Round(($now - $parsed).TotalHours, 1)
}

function Show-Feed([string]$Ics) {
    if ($Ics -notmatch 'BEGIN:VCALENDAR') {
        Write-Output "Antwort ist kein Kalender (Laenge $($Ics.Length))."
        return
    }
    $lines = ($Ics -replace "`r?`n[ `t]", '') -split "`r?`n"
    $events = New-Object System.Collections.ArrayList
    $current = $null
    foreach ($line in $lines) {
        if ($line -eq 'BEGIN:VEVENT') { $current = New-Object System.Collections.ArrayList; continue }
        if ($line -eq 'END:VEVENT') { [void]$events.Add($current); $current = $null; continue }
        if ($null -ne $current -and $line) { [void]$current.Add($line) }
    }
    Write-Output "Termine im Feed: $($events.Count)"

    # Art je Termin grob am ersten Wort der Ueberschrift erkennen.
    $kinds = @{}
    $samples = @{}
    foreach ($event in $events) {
        $summary = ($event | Where-Object { $_ -match '^SUMMARY[;:]' } | Select-Object -First 1) -replace '^SUMMARY[^:]*:', ''
        $kind = 'unbekannt'
        if ($summary -match '^\W*(Einsatz|.bung|Schicht|Reservierung|News|Alarm|Probealarm)') { $kind = $Matches[1] }
        $kinds[$kind] = 1 + $kinds[$kind]
        # Neuesten Termin je Art merken.
        $start = ($event | Where-Object { $_ -match '^DTSTART' } | Select-Object -First 1) -replace '^[^:]*:', ''
        if (-not $samples.ContainsKey($kind) -or $start -gt $samples[$kind].Start) {
            $samples[$kind] = @{ Start = $start; Lines = $event }
        }
    }
    foreach ($kind in $kinds.Keys) { Write-Output "  Art '$kind': $($kinds[$kind])" }

    foreach ($kind in $samples.Keys) {
        Write-Output ""
        Write-Output "--- Neuester Termin der Art '$kind' ---"
        foreach ($line in $samples[$kind].Lines) {
            if ($line -notmatch '^([A-Za-z0-9-]+)((?:;[^=;:]+=(?:"[^"]*"|[^;:]*))*):(.*)$') { continue }
            $name = $Matches[1].ToUpper()
            $params = $Matches[2]
            $value = $Matches[3]
            # Parameterwerte (z. B. Namen) maskieren, nur technische bleiben lesbar.
            $shownParams = ''
            foreach ($match in [regex]::Matches($params, ';([^=;:]+)=("[^"]*"|[^;:]*)')) {
                $key = $match.Groups[1].Value.ToUpper()
                $item = $match.Groups[2].Value
                if ($key -notin 'PARTSTAT', 'VALUE', 'TZID', 'ROLE', 'RSVP') { $item = Get-Masked $item }
                $shownParams += ";$key=$item"
            }
            if ($name -in 'DTSTART', 'DTEND', 'DTSTAMP', 'CREATED', 'LAST-MODIFIED') {
                $age = Get-Age $value
                $shown = "$(Get-Masked $value) (vor $age Stunden; negativ = in der Zukunft)"
            }
            elseif ($name -in 'STATUS', 'TRANSP', 'CLASS', 'SEQUENCE', 'PRIORITY') {
                $shown = $value
            }
            else {
                $shown = "$(Get-Masked $value) [Laenge $($value.Length)]"
            }
            Write-Output "$name$shownParams : $shown"
        }
    }
}

function Test-Feed([string]$Label, [string]$Uri, [hashtable]$Headers) {
    Write-Output ""
    Write-Output "=== $Label ==="
    try {
        $response = Invoke-WebRequest -Uri $Uri -Headers $Headers -UseBasicParsing -TimeoutSec 20
    }
    catch {
        # Die Fehlermeldung kann die URL enthalten, deshalb nur den Status zeigen.
        $status = if ($_.Exception.Response) { [int]$_.Exception.Response.StatusCode } else { 'keine Antwort' }
        Write-Output "Fehlgeschlagen: HTTP $status"
        return
    }
    Write-Output "HTTP $($response.StatusCode), Content-Type $($response.Headers['Content-Type'])"
    Show-Feed ([Text.Encoding]::UTF8.GetString($response.RawContentStream.ToArray()))
}

if ($Path) {
    Show-Feed ([IO.File]::ReadAllText((Resolve-Path $Path), [Text.Encoding]::UTF8))
    return
}

[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ProgressPreference = 'SilentlyContinue'

Write-Output 'Die Eingaben bleiben unsichtbar und werden nicht gespeichert.'
$url = Read-Secret 'URL der Basis-Authentifizierung (ohne ?user=...)'
$parsedUrl = $null
if (-not [uri]::TryCreate($url, [UriKind]::Absolute, [ref]$parsedUrl) -or
    $parsedUrl.Scheme -ne 'https' -or $parsedUrl.Host -notmatch '(^|\.)ff-agent\.com$' -or $parsedUrl.Query) {
    Write-Output 'Abbruch: erwartet wird eine https-Adresse bei ff-agent.com ohne Fragezeichen.'
    return
}
$user = Read-Secret 'Benutzername'
$password = Read-Secret 'Kennwort'

$token = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("${user}:${password}"))
Test-Feed 'Basis-Authentifizierung' $url @{ Authorization = "Basic $token" }
$query = "?user=$([uri]::EscapeDataString($user))&pw=$([uri]::EscapeDataString($password))"
Test-Feed 'Integrierte Authentifizierung' ($url + $query) @{}
