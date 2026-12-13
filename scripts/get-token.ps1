# Get a Cognito ID token for curl/Invoke-RestMethod tests of /issuer/* routes.
# Usage:  $env:TOKEN = .\scripts\get-token.ps1 -Email demo-issuer@example.com
param([Parameter(Mandatory = $true)][string]$Email, [string]$Stack = "realpaper")
$ErrorActionPreference = "Stop"
$p = @("--profile", "codequest", "--region", "ap-south-1")
$clientId = aws cloudformation describe-stacks --stack-name $Stack `
  --query "Stacks[0].Outputs[?OutputKey=='UserPoolClientId'].OutputValue" --output text @p
$secure = Read-Host "Password for $Email" -AsSecureString
$pw = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
aws cognito-idp initiate-auth --client-id $clientId --auth-flow USER_PASSWORD_AUTH `
  --auth-parameters "USERNAME=$Email,PASSWORD=$pw" `
  --query AuthenticationResult.IdToken --output text @p
