# Verify email addresses in Amazon SES (sandbox) so Real Paper can send to them.
# In the sandbox SES only sends FROM and TO verified addresses (max 200/day, 1/second).
#
#   .\scripts\ses-verify.ps1 -Emails sender@gmail.com, teammate1@gmail.com, teammate2@gmail.com
#   .\scripts\ses-verify.ps1 -Status            # show what is verified so far
#
# Each address gets an email from AWS with a link: click it within 24 hours.
# The addresses are typed here, never committed to the repo.
param(
    [string[]]$Emails = @(),
    [switch]$Status,
    [string]$ProfileName = "codequest",
    [string]$Region = "ap-south-1"
)
$ErrorActionPreference = "Stop"

foreach ($e in $Emails) {
    $e = $e.Trim()
    if ($e -notmatch '^[^@\s]+@[^@\s]+\.[^@\s]+$') { Write-Warning "skipping '$e' (not an email)"; continue }
    $existing = aws sesv2 list-email-identities --profile $ProfileName --region $Region `
        --query "EmailIdentities[?IdentityName=='$e'].IdentityName" --output text
    if ($existing) {
        Write-Host "already requested: $e"
    } else {
        aws sesv2 create-email-identity --email-identity $e --profile $ProfileName --region $Region | Out-Null
        Write-Host "verification email sent to $e (click the link in it)"
    }
}

if ($Status -or $Emails.Count -gt 0) {
    aws sesv2 list-email-identities --profile $ProfileName --region $Region `
        --query "EmailIdentities[].{Identity:IdentityName,Status:VerificationStatus}" --output table
    aws sesv2 get-account --profile $ProfileName --region $Region `
        --query "{ProductionAccess:ProductionAccessEnabled,Max24h:SendQuota.Max24HourSend,PerSecond:SendQuota.MaxSendRate}" --output table
}
