# ─── BANK PIPELINE TEST DATA GENERATOR ───────────────────────────────────────
# Run this in PowerShell from your bank-pipeline folder
# Make sure docker compose is running first

$api = "http://localhost:3001"

function Send-Deposit($account, $amount) {
  $body = "{`"account_no`": `"$account`", `"amount`": $amount}"
  $r = Invoke-WebRequest -Uri "$api/deposit" -Method POST -ContentType "application/json" -Body $body
  $content = $r.Content | ConvertFrom-Json
  Write-Host "✅ Deposit $amount → $account | txn: $($content.transaction_id)" -ForegroundColor Green
  Start-Sleep -Milliseconds 300
}

function Send-Transfer($from, $to, $amount) {
  $body = "{`"from_account`": `"$from`", `"to_account`": `"$to`", `"amount`": $amount}"
  $r = Invoke-WebRequest -Uri "$api/transfer" -Method POST -ContentType "application/json" -Body $body
  $content = $r.Content | ConvertFrom-Json
  Write-Host "✅ Transfer $amount | $from → $to | txn: $($content.transaction_id)" -ForegroundColor Cyan
  Start-Sleep -Milliseconds 300
}

function Send-FailedTransfer($from, $to, $amount) {
  $body = "{`"from_account`": `"$from`", `"to_account`": `"$to`", `"amount`": $amount}"
  $r = Invoke-WebRequest -Uri "$api/transfer" -Method POST -ContentType "application/json" -Body $body
  $content = $r.Content | ConvertFrom-Json
  Write-Host "🚫 Transfer $amount | $from → $to (expect failure) | txn: $($content.transaction_id)" -ForegroundColor Yellow
  Start-Sleep -Milliseconds 300
}

Write-Host "`n🏦 Starting bank pipeline data generation...`n" -ForegroundColor White

# ─── ROUND 1: Initial deposits ────────────────────────────────────────────────
Write-Host "--- Round 1: Deposits ---" -ForegroundColor White
Send-Deposit "ACC-001" 2000
Send-Deposit "ACC-002" 1500
Send-Deposit "ACC-003" 500
Send-Deposit "ACC-001" 750
Send-Deposit "ACC-002" 250

# ─── ROUND 2: Normal transfers ────────────────────────────────────────────────
Write-Host "`n--- Round 2: Transfers ---" -ForegroundColor White
Send-Transfer "ACC-001" "ACC-002" 500
Send-Transfer "ACC-002" "ACC-003" 300
Send-Transfer "ACC-003" "ACC-001" 100
Send-Transfer "ACC-001" "ACC-003" 200
Send-Transfer "ACC-002" "ACC-001" 400

# ─── ROUND 3: More deposits ────────────────────────────────────────────────────
Write-Host "`n--- Round 3: More deposits ---" -ForegroundColor White
Send-Deposit "ACC-003" 1000
Send-Deposit "ACC-001" 500
Send-Deposit "ACC-002" 800

# ─── ROUND 4: Transfers back and forth ────────────────────────────────────────
Write-Host "`n--- Round 4: Back and forth transfers ---" -ForegroundColor White
Send-Transfer "ACC-001" "ACC-002" 300
Send-Transfer "ACC-002" "ACC-003" 200
Send-Transfer "ACC-003" "ACC-002" 150
Send-Transfer "ACC-001" "ACC-003" 100
Send-Transfer "ACC-002" "ACC-001" 250

# ─── ROUND 5: Failed transactions ─────────────────────────────────────────────
Write-Host "`n--- Round 5: Failures (insufficient funds) ---" -ForegroundColor White
Send-FailedTransfer "ACC-003" "ACC-001" 99999
Send-FailedTransfer "ACC-002" "ACC-003" 99999
Send-FailedTransfer "ACC-001" "ACC-002" 99999

# ─── ROUND 6: Final deposits ──────────────────────────────────────────────────
Write-Host "`n--- Round 6: Final deposits ---" -ForegroundColor White
Send-Deposit "ACC-001" 1000
Send-Deposit "ACC-002" 1000
Send-Deposit "ACC-003" 1000

Write-Host "`n🎉 Done! 28 transactions sent." -ForegroundColor Green
Write-Host "Check your logs window to see them process in real time.`n" -ForegroundColor White

# ─── PRINT FINAL BALANCES ─────────────────────────────────────────────────────
Write-Host "--- Final balances from Redis ---" -ForegroundColor White
$accounts = @("ACC-001", "ACC-002", "ACC-003")
foreach ($acc in $accounts) {
  $r = Invoke-WebRequest -Uri "$api/balance/$acc" -Method GET
  $content = $r.Content | ConvertFrom-Json
  Write-Host "  $acc : `$$($content.balance)" -ForegroundColor Magenta
}
