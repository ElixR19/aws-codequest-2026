# Quick check that KMS asymmetric signing works on our account (run BEFORE the first deploy).
# Creates a throwaway ECC P-256 key, signs a message, verifies it, then schedules the key for deletion.
# Usage (from the repo root):  .\scripts\kms-smoke-test.ps1
$ErrorActionPreference = "Stop"
$p = @("--profile", "codequest", "--region", "ap-south-1")

$keyId = aws kms create-key --key-spec ECC_NIST_P256 --key-usage SIGN_VERIFY `
  --description "realpaper smoke test (delete me)" --query KeyMetadata.KeyId --output text @p
Write-Host "Created test key $keyId"

$msg = Join-Path $env:TEMP "rp-msg.txt"
$sig = Join-Path $env:TEMP "rp-sig.bin"
[IO.File]::WriteAllText($msg, "RP1|RP-TESTTEST|EV-TESTTE|abc|2026-12-13T00:00:00Z")

$sigB64 = aws kms sign --key-id $keyId --message-type RAW --signing-algorithm ECDSA_SHA_256 `
  --message fileb://$msg --query Signature --output text @p
[IO.File]::WriteAllBytes($sig, [Convert]::FromBase64String($sigB64))
Write-Host "Signed OK (signature is $($sigB64.Length) base64 chars)"

$valid = aws kms verify --key-id $keyId --message-type RAW --signing-algorithm ECDSA_SHA_256 `
  --message fileb://$msg --signature fileb://$sig --query SignatureValid --output text @p
Write-Host "SignatureValid = $valid   (should be True)"

aws kms schedule-key-deletion --key-id $keyId --pending-window-in-days 7 @p | Out-Null
Write-Host "Test key scheduled for deletion in 7 days. KMS signing works."
