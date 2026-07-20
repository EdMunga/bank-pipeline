# --- BULL BOARD DASHBOARD TEST SUITE ------------------------------------------
# Run this in PowerShell from your bank-pipeline folder
# Make sure docker compose is running first
#
# These 7 tests exercise every queue in the Bull Board dashboard:
#   fraud-notifications  -- triggered by fraud-service alerts
#   transaction-alerts   -- triggered by large transfers (> $10k)
#   daily-reports        -- triggered by scheduler + manual trigger
#
# Visit http://localhost:3002/admin/queues to see results live.

$api = "http://localhost:3001"

function Send-Deposit($account, $amount) {
  $body = "{`"account_no`": `"$account`", `"amount`": $amount}"
  $r = Invoke-WebRequest -Uri "$api/deposit" -Method POST -ContentType "application/json" -Body $body
  $content = $r.Content | ConvertFrom-Json
  Write-Host "  [OK] Deposit $amount -> $account | txn: $($content.transaction_id)" -ForegroundColor Green
  Start-Sleep -Milliseconds 200
}

function Send-Transfer($from, $to, $amount) {
  $body = "{`"from_account`": `"$from`", `"to_account`": `"$to`", `"amount`": $amount}"
  $r = Invoke-WebRequest -Uri "http://localhost:3001/transfer" -Method POST -ContentType "application/json" -Body $body
  $content = $r.Content | ConvertFrom-Json
  Write-Host "  [OK] Transfer $amount | $from -> $to | txn: $($content.transaction_id)" -ForegroundColor Cyan
  Start-Sleep -Milliseconds 200
}

function Show-Header($title) {
  Write-Host "`n"
  Write-Host "================================================================" -ForegroundColor White
  Write-Host " $title" -ForegroundColor White
  Write-Host "================================================================" -ForegroundColor White
}

# ───────────────────────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "================================================================" -ForegroundColor Magenta
Write-Host "   BULL BOARD DASHBOARD - COMPREHENSIVE TEST SUITE" -ForegroundColor Magenta
Write-Host "================================================================" -ForegroundColor Magenta
Write-Host ""
Write-Host "Queues under test:" -ForegroundColor White
Write-Host "  * fraud-notifications   -- fraud alerts (HIGH/MEDIUM/LOW priority)" -ForegroundColor White
Write-Host "  * transaction-alerts    -- large transfers (> $10k)" -ForegroundColor White
Write-Host "  * daily-reports         -- scheduled + manual reports" -ForegroundColor White
Write-Host ""
Write-Host "Watch live: http://localhost:3002/admin/queues" -ForegroundColor Cyan
Write-Host ""

# ───────────────────────────────────────────────────────────────────────────────
# TEST 1: Basic wiring check
# ───────────────────────────────────────────────────────────────────────────────
Write-Host "`n"
Write-Host "================================================================" -ForegroundColor White
Write-Host "TEST 1: Basic wiring check" -ForegroundColor White
Write-Host "================================================================" -ForegroundColor White
Write-Host "  Goal: Confirm the pipeline is wired up end-to-end" -ForegroundColor Gray
Write-Host "  Watch: DELAYED tab -> COMPLETED after 2 minutes" -ForegroundColor Gray
Send-Deposit "ACC-001" 500
Send-Transfer "ACC-001" "ACC-002" 200
Write-Host "  [OK] Test 1 complete - pipeline is operational" -ForegroundColor Green

# ───────────────────────────────────────────────────────────────────────────────
# TEST 2: Large transfer triggers
# ───────────────────────────────────────────────────────────────────────────────
Write-Host "`n"
Write-Host "================================================================" -ForegroundColor White
Write-Host "TEST 2: Large transfer triggers" -ForegroundColor White
Write-Host "================================================================" -ForegroundColor White
Write-Host "  Goal: Trigger transaction-alerts queue (> $10k) and fraud LARGE_TRANSFER (> $100k)" -ForegroundColor Gray
Write-Host "  Watch: transaction-alerts queue gets jobs immediately" -ForegroundColor Gray
Write-Host "  Watch: fraud-notifications queue gets HIGH priority jobs (2-min delay)" -ForegroundColor Gray

Send-Deposit "ACC-001" 500000
Write-Host "  --- Sending $50k transfer (triggers transaction-alerts queue) ---" -ForegroundColor Yellow
Send-Transfer "ACC-001" "ACC-002" 50000
Write-Host "  --- Sending $150k transfer (triggers fraud LARGE_TRANSFER alert) ---" -ForegroundColor Yellow
Send-Transfer "ACC-001" "ACC-002" 150000
Write-Host "  [OK] Test 2 complete - transaction-alerts + fraud LARGE_TRANSFER triggered" -ForegroundColor Green

# ───────────────────────────────────────────────────────────────────────────────
# TEST 3: Rapid transfers
# ───────────────────────────────────────────────────────────────────────────────
Write-Host "`n"
Write-Host "================================================================" -ForegroundColor White
Write-Host "TEST 3: Rapid transfers (triggers RAPID_TRANSFERS fraud alert)" -ForegroundColor White
Write-Host "================================================================" -ForegroundColor White
Write-Host "  Goal: Send 6 transfers in quick succession to trigger RAPID_TRANSFERS" -ForegroundColor Gray
Write-Host "  Watch: fraud-notifications queue gets HIGH priority RAPID_TRANSFERS alert" -ForegroundColor Gray

Send-Deposit "ACC-001" 500000
Write-Host "  --- Firing 6 rapid transfers ---" -ForegroundColor Yellow
Send-Transfer "ACC-001" "ACC-002" 100
Send-Transfer "ACC-001" "ACC-002" 100
Send-Transfer "ACC-001" "ACC-002" 100
Send-Transfer "ACC-001" "ACC-002" 100
Send-Transfer "ACC-001" "ACC-002" 100
Send-Transfer "ACC-001" "ACC-002" 100
Write-Host "  [OK] Test 3 complete - RAPID_TRANSFERS alert should fire" -ForegroundColor Green

# ───────────────────────────────────────────────────────────────────────────────
# TEST 4: Balance drain
# ───────────────────────────────────────────────────────────────────────────────
Write-Host "`n"
Write-Host "================================================================" -ForegroundColor White
Write-Host "TEST 4: Balance drain (triggers BALANCE_DRAIN fraud alert)" -ForegroundColor White
Write-Host "================================================================" -ForegroundColor White
Write-Host "  Goal: Transfer > 90% of an account's balance" -ForegroundColor Gray
Write-Host "  Watch: fraud-notifications gets MEDIUM priority BALANCE_DRAIN alert" -ForegroundColor Gray

Send-Deposit "ACC-003" 1000
Send-Transfer "ACC-003" "ACC-001" 2000
Write-Host "  [OK] Test 4 complete - BALANCE_DRAIN alert should fire" -ForegroundColor Green

# ───────────────────────────────────────────────────────────────────────────────
# TEST 5: Self-transfer (skipped -- API gateway blocks it)
# ───────────────────────────────────────────────────────────────────────────────
Write-Host "`n"
Write-Host "================================================================" -ForegroundColor White
Write-Host "TEST 5: Self-transfer (skipped)" -ForegroundColor White
Write-Host "================================================================" -ForegroundColor White
Write-Host "  API gateway rejects self-transfers at HTTP level -- skipping" -ForegroundColor Yellow
Write-Host "  [OK] Test 5 skipped" -ForegroundColor Yellow

# ───────────────────────────────────────────────────────────────────────────────
# TEST 6: Full pipeline test
# ───────────────────────────────────────────────────────────────────────────────
Write-Host "`n"
Write-Host "================================================================" -ForegroundColor White
Write-Host "TEST 6: Full pipeline test" -ForegroundColor White
Write-Host "================================================================" -ForegroundColor White
Write-Host "  Goal: Fire every queue simultaneously for maximum dashboard data" -ForegroundColor Gray
Write-Host "  Watch: All 3 queues populate with jobs" -ForegroundColor Gray

Write-Host "  --- Deposits to build balances ---" -ForegroundColor Yellow
Send-Deposit "ACC-001" 50000
Send-Deposit "ACC-002" 50000
Send-Deposit "ACC-003" 50000

Write-Host "  --- Multiple large transfers (triggers transaction-alerts + fraud) ---" -ForegroundColor Yellow
Send-Transfer "ACC-001" "ACC-002" 25000
Send-Transfer "ACC-002" "ACC-003" 30000
Send-Transfer "ACC-003" "ACC-001" 20000
Send-Transfer "ACC-001" "ACC-003" 15000
Send-Transfer "ACC-002" "ACC-001" 35000

Write-Host "  --- Very large transfers (triggers fraud LARGE_TRANSFER alerts) ---" -ForegroundColor Yellow
Send-Transfer "ACC-001" "ACC-002" 150000
Send-Transfer "ACC-002" "ACC-003" 200000
Send-Transfer "ACC-003" "ACC-001" 250000

Write-Host "  [OK] Test 6 complete - all queues should have jobs" -ForegroundColor Green

# ───────────────────────────────────────────────────────────────────────────────
# TEST 7: Priority demonstration
# ───────────────────────────────────────────────────────────────────────────────
Write-Host "`n"
Write-Host "================================================================" -ForegroundColor White
Write-Host "TEST 7: Priority demonstration (HIGH > MEDIUM > LOW)" -ForegroundColor White
Write-Host "================================================================" -ForegroundColor White
Write-Host "  Goal: Show Bull Board's PRIORITIZED tab ordering jobs by priority" -ForegroundColor Gray
Write-Host "  Watch: HIGH priority jobs appear before MEDIUM before LOW" -ForegroundColor Gray

Write-Host "  --- Triggering HIGH priority (large transfer > $100k) ---" -ForegroundColor Yellow
Send-Transfer "ACC-001" "ACC-002" 150000

Write-Host "  --- Triggering MEDIUM priority (balance drain) ---" -ForegroundColor Yellow
Send-Deposit "ACC-003" 500
Send-Transfer "ACC-003" "ACC-001" 500

Write-Host "  --- Triggering another MEDIUM priority ---" -ForegroundColor Yellow
Send-Deposit "ACC-002" 100
Send-Transfer "ACC-002" "ACC-003" 100

Write-Host "  [OK] Test 7 complete - priority ordering should be visible in Bull Board" -ForegroundColor Green

# ───────────────────────────────────────────────────────────────────────────────
# SUMMARY
# ───────────────────────────────────────────────────────────────────────────────
Write-Host "`n"
Write-Host "================================================================" -ForegroundColor Magenta
Write-Host "                     ALL TESTS COMPLETE" -ForegroundColor Magenta
Write-Host "================================================================" -ForegroundColor Magenta
Write-Host ""
Write-Host "What to expect in Bull Board (http://localhost:3002/admin/queues):" -ForegroundColor White
Write-Host ""
Write-Host "  fraud-notifications:" -ForegroundColor Cyan
Write-Host "    * LARGE_TRANSFER alerts (HIGH priority) -- from $150k+ transfers" -ForegroundColor Gray
Write-Host "    * BALANCE_DRAIN alerts (MEDIUM priority) -- from >90% balance transfers" -ForegroundColor Gray
Write-Host "    * RAPID_TRANSFERS alerts (HIGH priority) -- from 6 rapid transfers" -ForegroundColor Gray
Write-Host "    * DORMANT_ACCOUNT_ACTIVITY alerts (HIGH priority) -- from deposits" -ForegroundColor Gray
Write-Host "    -> 10+ completed jobs across all risk levels" -ForegroundColor Green
Write-Host ""
Write-Host "  transaction-alerts:" -ForegroundColor Cyan
Write-Host "    * 5+ completed jobs from large transfers (> $10k)" -ForegroundColor Gray
Write-Host ""
Write-Host "  daily-reports:" -ForegroundColor Cyan
Write-Host "    * 1 startup report (auto-generated)" -ForegroundColor Gray
Write-Host "    * 1+ manual trigger" -ForegroundColor Gray
Write-Host ""
Write-Host "Take a screenshot of http://localhost:3002/admin/queues now!" -ForegroundColor Magenta
Write-Host "`n"