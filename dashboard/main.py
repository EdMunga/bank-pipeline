import asyncio
import httpx
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

app = FastAPI()

ANALYTICS = "http://analytics-service:8000"
FRAUD     = "http://fraud-service:8001"

@app.get("/", response_class=HTMLResponse)
async def dashboard():
    async with httpx.AsyncClient(timeout=10.0) as client:
        def _safe_json(r):
            try: return r.json()
            except: return {}

        results = await asyncio.gather(
            client.get(f"{ANALYTICS}/dashboard/accounts"),
            client.get(f"{ANALYTICS}/dashboard/transactions"),
            client.get(f"{ANALYTICS}/dashboard/top-accounts"),
            client.get(f"{ANALYTICS}/dashboard/alerts"),
            client.get(f"{ANALYTICS}/dashboard/volume"),
            client.get(f"{ANALYTICS}/dashboard/recent-transfers"),
            return_exceptions=True,
        )
        def _result(r, default):
            return _safe_json(r) if not isinstance(r, BaseException) else default

        accounts = _result(results[0], {"total_accounts": 0, "total_balance": 0, "average_balance": 0})
        txns     = _result(results[1], {"total_transactions": 0, "deposits": 0, "transfers": 0, "failed_transfers": 0})
        top      = _result(results[2], [])
        alerts   = _result(results[3], [])
        volume   = _result(results[4], [])
        transfers = _result(results[5], [])

    alert_rows = ""
    for a in alerts[:10]:
        color = {"HIGH": "#ef4444", "MEDIUM": "#f59e0b", "LOW": "#6b7280"}.get(a["risk_level"], "#6b7280")
        alert_rows += f"""
        <tr>
          <td>{a['account_no']}</td>
          <td>{a['alert_type']}</td>
          <td style="color:{color}; font-weight:600">{a['risk_level']}</td>
          <td style="font-size:12px;color:#6b7280">{a['description']}</td>
          <td style="font-size:12px;color:#6b7280">{a['created_at'][:19]}</td>
        </tr>"""

    account_rows = ""
    for a in top:
        account_rows += f"""
        <tr>
          <td>{a['account_no']}</td>
          <td>{a['owner_name']}</td>
          <td style="font-weight:600">${a['balance']:,.2f}</td>
        </tr>"""

    transfer_rows = ""
    for t in transfers[:20]:
        status_color = "#10b981" if t["status"] == "completed" else "#ef4444" if t["status"] == "failed" else "#6b7280"
        transfer_rows += f"""
        <tr>
          <td>{t.get('from_account', '-')}</td>
          <td>{t['to_account']}</td>
          <td style="font-weight:600">${t['amount']:,.2f}</td>
          <td style="color:{status_color}">{t['status']}</td>
          <td style="font-size:12px;color:#6b7280">{t['created_at'][:19]}</td>
        </tr>"""

    volume_bars = ""
    if volume:
        max_amt = max(v["amount"] for v in volume) or 1
        for v in volume:
            pct = (v["amount"] / max_amt) * 100
            volume_bars += f"""
            <div style="display:flex;align-items:center;gap:12px;margin-bottom:8px">
              <span style="width:90px;font-size:12px;color:#6b7280">{v['date']}</span>
              <div style="flex:1;background:#f3f4f6;border-radius:4px;height:24px">
                <div style="width:{pct}%;background:#3b82f6;border-radius:4px;height:24px;display:flex;align-items:center;padding-left:8px">
                  <span style="color:white;font-size:11px;font-weight:600">${v['amount']:,.0f}</span>
                </div>
              </div>
            </div>"""

    return f"""<!DOCTYPE html>
<html>
<head>
  <title>Bank Pipeline Dashboard</title>
  <meta charset="utf-8">
  <meta http-equiv="refresh" content="60">
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #f9fafb; color: #111827; }}
    .header {{ background: #1e40af; color: white; padding: 20px 32px; display:flex; justify-content:space-between; align-items:center; }}
    .header h1 {{ font-size: 22px; font-weight: 600; }}
    .header span {{ font-size: 12px; opacity: 0.7; }}
    .grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; padding: 24px 32px 0; }}
    .card {{ background: white; border-radius: 12px; padding: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }}
    .stat-label {{ font-size: 12px; color: #6b7280; margin-bottom: 6px; text-transform: uppercase; letter-spacing: 0.05em; }}
    .stat-value {{ font-size: 28px; font-weight: 700; color: #111827; }}
    .stat-sub {{ font-size: 12px; color: #6b7280; margin-top: 4px; }}
    .section {{ padding: 24px 32px; }}
    .section h2 {{ font-size: 16px; font-weight: 600; margin-bottom: 16px; color: #374151; }}
    .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
    .three-col {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 16px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th {{ text-align: left; padding: 8px 12px; background: #f9fafb; color: #6b7280; font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; border-bottom: 1px solid #e5e7eb; }}
    td {{ padding: 10px 12px; border-bottom: 1px solid #f3f4f6; }}
    tr:last-child td {{ border-bottom: none; }}
    .form-card {{ background: white; border-radius: 12px; padding: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }}
    .form-card h3 {{ font-size: 14px; font-weight: 600; margin-bottom: 14px; color: #374151; }}
    .form-row {{ display: flex; flex-direction: column; gap: 8px; margin-bottom: 12px; }}
    label {{ font-size: 12px; color: #6b7280; font-weight: 500; }}
    input {{ padding: 8px 12px; border: 1px solid #d1d5db; border-radius: 6px; font-size: 13px; width: 100%; outline: none; }}
    input:focus {{ border-color: #3b82f6; box-shadow: 0 0 0 2px rgba(59,130,246,0.15); }}
    button {{ padding: 9px 16px; border-radius: 6px; border: none; font-size: 13px; font-weight: 500; cursor: pointer; width: 100%; margin-top: 4px; }}
    .btn-blue {{ background: #3b82f6; color: white; }}
    .btn-green {{ background: #10b981; color: white; }}
    .btn-purple {{ background: #8b5cf6; color: white; }}
    .btn-blue:hover {{ background: #2563eb; }}
    .btn-green:hover {{ background: #059669; }}
    .btn-purple:hover {{ background: #7c3aed; }}
    .result {{ margin-top: 10px; padding: 10px; border-radius: 6px; font-size: 12px; display: none; }}
    .result.success {{ background: #d1fae5; color: #065f46; }}
    .result.error {{ background: #fee2e2; color: #991b1b; }}
    .live-badge {{ display:inline-block; background:#dcfce7; color:#166534; font-size:11px; padding:2px 8px; border-radius:10px; margin-left:8px; }}
  </style>
</head>
<body>
  <div class="header">
    <h1>🏦 Bank Pipeline Dashboard</h1>
    <span>Auto-refreshes every 60 seconds &nbsp;|&nbsp; <span class="live-badge">● LIVE</span></span>
  </div>

  <!-- STATS ROW -->
  <div class="grid">
    <div class="card">
      <div class="stat-label">Total Accounts</div>
      <div class="stat-value">{accounts['total_accounts']}</div>
      <div class="stat-sub">Active accounts</div>
    </div>
    <div class="card">
      <div class="stat-label">Total Balance</div>
      <div class="stat-value">${accounts['total_balance']:,.0f}</div>
      <div class="stat-sub">Avg ${accounts['average_balance']:,.2f} per account</div>
    </div>
    <div class="card">
      <div class="stat-label">Total Transactions</div>
      <div class="stat-value">{txns['total_transactions']}</div>
      <div class="stat-sub">{txns['deposits']} deposits · {txns['transfers']} transfers</div>
    </div>
    <div class="card">
      <div class="stat-label">Failed Transfers</div>
      <div class="stat-value" style="color:#ef4444">{txns['failed_transfers']}</div>
      <div class="stat-sub">Insufficient funds / errors</div>
    </div>
  </div>

  <!-- FORMS ROW -->
  <div class="section">
    <h2>Send Transactions</h2>
    <div class="three-col">

      <!-- DEPOSIT FORM -->
      <div class="form-card">
        <h3>💰 Deposit</h3>
        <div class="form-row">
          <label>Account Number</label>
          <input id="dep-account" placeholder="ACC-001" />
        </div>
        <div class="form-row">
          <label>Amount ($)</label>
          <input id="dep-amount" type="number" placeholder="500" />
        </div>
        <button class="btn-green" onclick="sendDeposit()">Send Deposit</button>
        <div id="dep-result" class="result"></div>
      </div>

      <!-- TRANSFER FORM -->
      <div class="form-card">
        <h3>💸 Transfer</h3>
        <div class="form-row">
          <label>From Account</label>
          <input id="tr-from" placeholder="ACC-001" />
        </div>
        <div class="form-row">
          <label>To Account</label>
          <input id="tr-to" placeholder="ACC-002" />
        </div>
        <div class="form-row">
          <label>Amount ($)</label>
          <input id="tr-amount" type="number" placeholder="200" />
        </div>
        <button class="btn-blue" onclick="sendTransfer()">Send Transfer</button>
        <div id="tr-result" class="result"></div>
      </div>

      <!-- CREATE ACCOUNT FORM -->
      <div class="form-card">
        <h3>🧾 Create Account</h3>
        <div class="form-row">
          <label>Account Number</label>
          <input id="acc-no" placeholder="ACC-004" />
        </div>
        <div class="form-row">
          <label>Owner Name</label>
          <input id="acc-name" placeholder="David Mensah" />
        </div>
        <div class="form-row">
          <label>Initial Balance ($)</label>
          <input id="acc-balance" type="number" placeholder="1000" />
        </div>
        <button class="btn-purple" onclick="createAccount()">Create Account</button>
        <div id="acc-result" class="result"></div>
      </div>

    </div>
  </div>

  <!-- DATA ROW -->
  <div class="section">
    <div class="two-col">

      <!-- TOP ACCOUNTS -->
      <div class="card">
        <h2 style="font-size:14px;font-weight:600;margin-bottom:12px;color:#374151">Top Accounts by Balance</h2>
        <table>
          <thead><tr><th>Account</th><th>Owner</th><th>Balance</th></tr></thead>
          <tbody>{account_rows}</tbody>
        </table>
      </div>

      <!-- DAILY VOLUME -->
      <div class="card">
        <h2 style="font-size:14px;font-weight:600;margin-bottom:12px;color:#374151">Daily Transaction Volume</h2>
        {volume_bars if volume_bars else '<p style="color:#6b7280;font-size:13px">No data yet</p>'}
      </div>

    </div>
  </div>

  <!-- RECENT TRANSFERS -->
  <div class="section">
    <div class="card">
      <h2 style="font-size:14px;font-weight:600;margin-bottom:12px;color:#374151">Recent Transfers</h2>
      <table>
        <thead><tr><th>From</th><th>To</th><th>Amount</th><th>Status</th><th>Time</th></tr></thead>
        <tbody>
          {transfer_rows if transfer_rows else '<tr><td colspan="5" style="color:#6b7280;text-align:center;padding:20px">No transfers yet</td></tr>'}
        </tbody>
      </table>
    </div>
  </div>

  <!-- FRAUD ALERTS -->
  <div class="section">
    <div class="card">
      <h2 style="font-size:14px;font-weight:600;margin-bottom:12px;color:#374151">🚨 Recent Fraud Alerts</h2>
      <table>
        <thead><tr><th>Account</th><th>Type</th><th>Risk</th><th>Description</th><th>Time</th></tr></thead>
        <tbody>{alert_rows if alert_rows else '<tr><td colspan="5" style="color:#6b7280;text-align:center;padding:20px">No alerts</td></tr>'}</tbody>
      </table>
    </div>
  </div>

  <script>
    const API = 'http://localhost:8000';

    function showResult(id, ok, msg) {{
      const el = document.getElementById(id);
      el.className = 'result ' + (ok ? 'success' : 'error');
      el.textContent = msg;
      el.style.display = 'block';
      setTimeout(() => {{ el.style.display = 'none'; }}, 5000);
    }}

    async function sendDeposit() {{
      const account_no = document.getElementById('dep-account').value.trim();
      const amount = parseFloat(document.getElementById('dep-amount').value);
      if (!account_no || !amount) return showResult('dep-result', false, 'Fill in all fields');
      try {{
        const r = await fetch(API + '/dashboard/deposit', {{
          method: 'POST', headers: {{'Content-Type': 'application/json'}},
          body: JSON.stringify({{ account_no, amount }})
        }});
        const d = await r.json();
        if (r.ok) showResult('dep-result', true, '✅ ' + d.message);
        else showResult('dep-result', false, '❌ ' + (d.detail || 'Error'));
      }} catch(e) {{ showResult('dep-result', false, '❌ Network error'); }}
    }}

    async function sendTransfer() {{
      const from_account = document.getElementById('tr-from').value.trim();
      const to_account = document.getElementById('tr-to').value.trim();
      const amount = parseFloat(document.getElementById('tr-amount').value);
      if (!from_account || !to_account || !amount) return showResult('tr-result', false, 'Fill in all fields');
      try {{
        const r = await fetch(API + '/dashboard/transfer', {{
          method: 'POST', headers: {{'Content-Type': 'application/json'}},
          body: JSON.stringify({{ from_account, to_account, amount }})
        }});
        const d = await r.json();
        if (r.ok) showResult('tr-result', true, '✅ ' + d.message);
        else showResult('tr-result', false, '❌ ' + (d.detail || 'Error'));
      }} catch(e) {{ showResult('tr-result', false, '❌ Network error'); }}
    }}

    async function createAccount() {{
      const account_no = document.getElementById('acc-no').value.trim();
      const owner_name = document.getElementById('acc-name').value.trim();
      const initial_balance = parseFloat(document.getElementById('acc-balance').value) || 0;
      if (!account_no || !owner_name) return showResult('acc-result', false, 'Fill in all fields');
      try {{
        const r = await fetch(API + '/dashboard/accounts', {{
          method: 'POST', headers: {{'Content-Type': 'application/json'}},
          body: JSON.stringify({{ account_no, owner_name, initial_balance }})
        }});
        const d = await r.json();
        if (r.ok) showResult('acc-result', true, '✅ ' + d.message);
        else showResult('acc-result', false, '❌ ' + (d.detail || 'Error'));
      }} catch(e) {{ showResult('acc-result', false, '❌ Network error'); }}
    }}
  </script>
</body>
</html>"""