# Create a trusted issuer in the Cognito user pool and add them to the "issuers" group.
# Usage:  .\scripts\create-issuer.ps1 -Email demo-issuer@example.com
# It asks for the password (hidden) so it never lands in your shell history or the repo.
param(
  [Parameter(Mandatory = $true)][string]$Email,
  [string]$Stack = "realpaper"
)
$ErrorActionPreference = "Stop"
$p = @("--profile", "codequest", "--region", "ap-south-1")

$poolId = aws cloudformation describe-stacks --stack-name $Stack `
  --query "Stacks[0].Outputs[?OutputKey=='UserPoolId'].OutputValue" --output text @p
Write-Host "User pool: $poolId"

$secure = Read-Host "Password for $Email (min 10 chars, upper, lower, number)" -AsSecureString
$pw = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))

aws cognito-idp admin-create-user --user-pool-id $poolId --username $Email `
  --user-attributes Name=email,Value=$Email Name=email_verified,Value=true `
  --message-action SUPPRESS @p | Out-Null
aws cognito-idp admin-set-user-password --user-pool-id $poolId --username $Email `
  --password $pw --permanent @p
aws cognito-idp admin-add-user-to-group --user-pool-id $poolId --username $Email `
  --group-name issuers @p
Write-Host "Issuer $Email created and added to 'issuers'."
