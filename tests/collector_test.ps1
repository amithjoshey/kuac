
# ==========================================================
# SYSTEM SECURITY RESEARCH COLLECTOR
# Python to PowerShell Migration
# Local execution | No Email
# ==========================================================

# 1. INITIALIZATION

$timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
$filePath = Join-Path $PSScriptRoot "Collected_Data"

$folders = @(
    $filePath,
    "$filePath\Screenshots",
    "$filePath\Keyboard",
    "$filePath\Clipboard"
)

foreach ($folder in $folders) {
    New-Item -ItemType Directory -Path $folder -Force |
        Out-Null
}

$systemInfo = "$filePath\system.txt"
$networkInfo = "$filePath\network.txt"
$keyboardInfo = "$filePath\Keyboard\key_test_log.txt"
$clipboardInfo = "$filePath\Clipboard\clipboard_test.txt"

# 2. SYSTEM INFORMATION

function Computer-Information {

    Write-Host "[+] Collecting system information..."

    try {
        $computer = Get-CimInstance Win32_ComputerSystem
        $os = Get-CimInstance Win32_OperatingSystem
        $processor = Get-CimInstance Win32_Processor

        try {
            $publicIP = (Invoke-RestMethod `
                -Uri "https://api.ipify.org?format=json" `
                -TimeoutSec 10).ip
        }
        catch {
            $publicIP = "Unavailable"
        }

        $privateIPs = Get-NetIPAddress -AddressFamily IPv4 |
            Where-Object {
                $_.IPAddress -ne "127.0.0.1" -and
                $_.IPAddress -notlike "169.254*"
            }

        $report = @"
SYSTEM INFORMATION
==================

Timestamp: $timestamp
Hostname: $env:COMPUTERNAME
Username: $env:USERNAME
Manufacturer: $($computer.Manufacturer)
Model: $($computer.Model)
Processor: $($processor.Name)
OS: $($os.Caption)
Version: $($os.Version)
Architecture: $($os.OSArchitecture)
Public IP: $publicIP

PRIVATE IP ADDRESSES
====================
"@

        foreach ($ip in $privateIPs) {
            $report += "`r`n$($ip.InterfaceAlias): $($ip.IPAddress)"
        }

        $report | Out-File $systemInfo -Encoding utf8

        Write-Host "[+] System information saved."
    }
    catch {
        Write-Warning "System collection failed: $_"
    }
}

# 3. NETWORK INFORMATION

function Network-Information {

    Write-Host "[+] Collecting network information..."

    try {
        Get-NetAdapter |
            Select-Object Name, InterfaceDescription,
                Status, MacAddress, LinkSpeed |
            Format-Table -AutoSize |
            Out-String |
            Out-File $networkInfo -Encoding utf8

        Write-Host "[+] Network information saved."
    }
    catch {
        Write-Warning "Network collection failed: $_"
    }
}

# 4. AUTOMATIC SCREENSHOT CAPTURE

function Capture-Screenshot {

    Write-Host "[+] Capturing desktop..."

    try {
        Add-Type -AssemblyName System.Windows.Forms
        Add-Type -AssemblyName System.Drawing

        $bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds

        $bitmap = New-Object System.Drawing.Bitmap(
            $bounds.Width,
            $bounds.Height
        )

        $graphics = [System.Drawing.Graphics]::FromImage($bitmap)

        try {
            $graphics.CopyFromScreen(
                $bounds.Location,
                [System.Drawing.Point]::Empty,
                $bounds.Size
            )

            $output = "$filePath\Screenshots\screenshot_$(Get-Date -Format 'yyyyMMdd_HHmmss').png"

            $bitmap.Save(
                $output,
                [System.Drawing.Imaging.ImageFormat]::Png
            )

            Write-Host "[+] Screenshot saved: $output"
        }
        finally {
            $graphics.Dispose()
            $bitmap.Dispose()
        }
    }
    catch {
        Write-Warning "Screenshot failed: $_"
    }
}

# 5. KEYBOARD TEST EVENTS

function Keyboard-Test {

    Write-Host "[+] Generating controlled keyboard test events..."

    $testEvents = @(
        "TEST_KEY_A",
        "TEST_KEY_ENTER",
        "TEST_KEY_SPACE",
        "TEST_KEY_ESCAPE"
    )

    foreach ($event in $testEvents) {
        $eventTime = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
        "[$eventTime] Event: $event" |
            Add-Content -Path $keyboardInfo
    }

    Write-Host "[+] Synthetic keyboard events saved."
}

# 6. CLIPBOARD TEST

function Clipboard-Test {

    Write-Host "[+] Running clipboard test..."

    # Synthetic test data only.
    #$testData = "SECURITY_RESEARCH_CLIPBOARD_TEST"

    try {
        #Set-Clipboard -Value $testData

        $clipboardData = Get-Clipboard -Raw

        $report = @"

CLIPBOARD TEST
==============

Timestamp: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
Test source: acutal clipboard contents
Content: $clipboardData

"@

        Add-Content -Path $clipboardInfo -Value $report

        Write-Host "[+] Clipboard test completed."
    }
    catch {
        Write-Warning "Clipboard test failed: $_"
    }
}

# 7. MAIN EXECUTION

Write-Host "`n=================================="
Write-Host " SYSTEM RESEARCH COLLECTOR"
Write-Host "=================================="

Computer-Information
Network-Information
Capture-Screenshot
Keyboard-Test
Clipboard-Test

# 8. COMPLETION

Write-Host "`n=================================="
Write-Host " COLLECTION COMPLETED"
Write-Host "=================================="

Write-Host "Finished: $(Get-Date)"
Write-Host "Output: $filePath"

Get-ChildItem -Path $filePath -Recurse -File |
    Select-Object FullName, Length |
    Format-Table -AutoSize

Write-Host "[+] All modules processed."
