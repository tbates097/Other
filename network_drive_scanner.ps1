# Network Drive Scanner PowerShell Script
# Scans a network drive for folders containing EngOnly subfolders with SO_ prefixed folders.

param(
    [Parameter(Mandatory=$true, HelpMessage="Path to the network drive to scan")]
    [string]$NetworkPath,
    
    [Parameter(Mandatory=$false, HelpMessage="Output file to save results")]
    [string]$OutputFile,
    
    [Parameter(Mandatory=$false, HelpMessage="Enable verbose output")]
    [switch]$Verbose
)

function Scan-NetworkDriveForSOFolders {
    param(
        [string]$NetworkPath
    )
    
    $matchingFolders = @()
    
    # Check if network path exists
    if (-not (Test-Path -Path $NetworkPath)) {
        Write-Host "Error: Network path '$NetworkPath' does not exist or is not accessible." -ForegroundColor Red
        return $matchingFolders
    }
    
    if (-not (Get-Item $NetworkPath).PSIsContainer) {
        Write-Host "Error: '$NetworkPath' is not a directory." -ForegroundColor Red
        return $matchingFolders
    }
    
    Write-Host "Scanning network drive: $NetworkPath" -ForegroundColor Green
    Write-Host ("-" * 50)
    
    try {
        # Get all folders in the network drive
        $mainFolders = Get-ChildItem -Path $NetworkPath -Directory -ErrorAction SilentlyContinue
        Write-Host "Found $($mainFolders.Count) main folders to scan..." -ForegroundColor Yellow
        
        foreach ($mainFolder in $mainFolders) {
            try {
                Write-Host "Checking: $($mainFolder.Name)" -NoNewline
                
                # Check if EngOnly folder exists
                $engOnlyPath = Join-Path -Path $mainFolder.FullName -ChildPath "EngOnly"
                
                if (Test-Path -Path $engOnlyPath -PathType Container) {
                    # Look for folders beginning with SO_ inside EngOnly
                    $soFolders = @()
                    try {
                        $engOnlyContents = Get-ChildItem -Path $engOnlyPath -Directory -ErrorAction SilentlyContinue
                        foreach ($item in $engOnlyContents) {
                            if ($item.Name.StartsWith("SO_")) {
                                $soFolders += $item.Name
                            }
                        }
                    }
                    catch {
                        Write-Host " ... Permission denied accessing EngOnly" -ForegroundColor Yellow
                        continue
                    }
                    
                    if ($soFolders.Count -gt 0) {
                        $matchingFolders += $mainFolder.Name
                        Write-Host " ... ✓ Found $($soFolders.Count) SO_ folder(s): $($soFolders -join ', ')" -ForegroundColor Green
                    }
                    else {
                        Write-Host " ... EngOnly exists but no SO_ folders found" -ForegroundColor Gray
                    }
                }
                else {
                    Write-Host " ... No EngOnly folder" -ForegroundColor Gray
                }
            }
            catch {
                Write-Host " ... Error: $($_.Exception.Message)" -ForegroundColor Red
                continue
            }
        }
    }
    catch {
        Write-Host "Error scanning network path: $($_.Exception.Message)" -ForegroundColor Red
        return $matchingFolders
    }
    
    return $matchingFolders
}

# Main execution
Write-Host "Network Drive Scanner" -ForegroundColor Cyan
Write-Host "===================" -ForegroundColor Cyan
Write-Host ""

$results = Scan-NetworkDriveForSOFolders -NetworkPath $NetworkPath

# Display results
Write-Host ""
Write-Host ("=" * 60) -ForegroundColor Cyan
Write-Host "SCAN RESULTS" -ForegroundColor Cyan
Write-Host ("=" * 60) -ForegroundColor Cyan

if ($results.Count -gt 0) {
    Write-Host ""
    Write-Host "Found $($results.Count) main folder(s) with EngOnly/SO_ structure:" -ForegroundColor Green
    Write-Host ""
    
    for ($i = 0; $i -lt $results.Count; $i++) {
        Write-Host ("{0,3}. {1}" -f ($i + 1), $results[$i]) -ForegroundColor White
    }
    
    # Save to file if specified
    if ($OutputFile) {
        try {
            $output = @()
            $output += "Network Drive Scanner Results"
            $output += "Scanned Path: $NetworkPath"
            $output += "Found $($results.Count) matching folders:"
            $output += ""
            $results | ForEach-Object { $output += $_ }
            
            $output | Out-File -FilePath $OutputFile -Encoding UTF8
            Write-Host ""
            Write-Host "Results saved to: $OutputFile" -ForegroundColor Green
        }
        catch {
            Write-Host ""
            Write-Host "Error saving to file: $($_.Exception.Message)" -ForegroundColor Red
        }
    }
}
else {
    Write-Host ""
    Write-Host "No folders found with the specified EngOnly/SO_ structure." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Scan completed." -ForegroundColor Green
