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
            client.get(f"{ANALYTICS}/dashboard/complete-deposits"),
            return_exceptions=True,
        )
        def _result(r, default):
            return _safe_json(r) if not isinstance(r, BaseException) else default

        accounts  = _result(results[0], {"total_accounts": 0, "total_balance": 0, "average_balance": 0})
        txns      = _result(results[1], {"total_transactions": 0, "deposits": 0, "transfers": 0, "failed_transfers": 0})
        top       = _result(results[2], [])
        alerts    = _result(results[3], [])
        volume    = _result(results[4], [])
        transfers = _result(results[5], [])
        deposits  = _result(results[6], [])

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

    deposit_rows = ""
    for d in deposits[:20]:
        deposit_rows += f"""
        <tr>
          <td>{d['transaction_id'][:8]}...</td>
          <td>{d['account_no']}</td>
          <td style="font-weight:600;color:#10b981">+${d['amount']:,.2f}</td>
          <td style="color:#10b981">{d['status']}</td>
          <td style="font-size:12px;color:#6b7280">{d['created_at'][:19]}</td>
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
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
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

    /* ─── FinanceGPT Chat Widget ──────────────────────────────────────────── */

    /* Toggle button */
    .fg-btn {{
      position: fixed; bottom: 24px; right: 24px;
      width: 56px; height: 56px; border-radius: 50%;
      background: linear-gradient(135deg, #3b82f6, #8b5cf6);
      color: white; border: none; font-size: 24px;
      cursor: pointer;
      box-shadow: 0 4px 20px rgba(59,130,246,0.35);
      z-index: 9999;
      display: flex; align-items: center; justify-content: center;
      transition: transform 0.2s, box-shadow 0.2s;
    }}
    .fg-btn:hover {{ transform: scale(1.08); box-shadow: 0 6px 28px rgba(59,130,246,0.5); }}
    .fg-btn:active {{ transform: scale(0.95); }}

    /* Main panel */
    .fg-panel {{
      position: fixed;
      top: 20px; right: 20px;
      width: 440px;
      height: calc(100vh - 40px);
      max-height: 900px;
      background: #ffffff;
      border-radius: 18px;
      box-shadow: 0 8px 48px rgba(0,0,0,0.18), 0 2px 8px rgba(0,0,0,0.06);
      z-index: 9998;
      display: flex;
      flex-direction: column;
      overflow: hidden;
      transform: translateX(calc(100% + 40px));
      opacity: 0;
      transition: transform 0.3s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.25s ease;
      will-change: transform, opacity;
    }}
    .fg-panel.open {{
      transform: translateX(0);
      opacity: 1;
    }}

    /* Header */
    .fg-head {{
      background: linear-gradient(135deg, #1e40af 0%, #6d28d9 100%);
      color: white;
      padding: 16px 18px;
      display: flex;
      align-items: center;
      gap: 12px;
      flex-shrink: 0;
    }}
    .fg-head-icon {{
      width: 36px; height: 36px;
      background: rgba(255,255,255,0.15);
      border-radius: 10px;
      display: flex; align-items: center; justify-content: center;
      font-size: 20px;
      flex-shrink: 0;
    }}
    .fg-head-info {{ flex: 1; min-width: 0; }}
    .fg-head-title {{ font-size: 15px; font-weight: 700; letter-spacing: -0.01em; display: flex; align-items: center; gap: 8px; }}
    .fg-head-subtitle {{ font-size: 11px; opacity: 0.75; margin-top: 1px; }}
    .fg-head-actions {{ display: flex; gap: 4px; align-items: center; flex-shrink: 0; }}
    .fg-head-btn {{
      background: rgba(255,255,255,0.12);
      border: none; color: white;
      width: 30px; height: 30px;
      border-radius: 8px;
      cursor: pointer;
      font-size: 16px;
      display: flex; align-items: center; justify-content: center;
      transition: background 0.15s;
      margin: 0;
    }}
    .fg-head-btn:hover {{ background: rgba(255,255,255,0.25); }}

    /* Status dot */
    .fg-status-dot {{
      width: 7px; height: 7px;
      border-radius: 50%;
      background: #22c55e;
      display: inline-block;
      box-shadow: 0 0 0 3px rgba(34,197,94,0.2);
      animation: fgPulse 2s infinite;
    }}
    @keyframes fgPulse {{
      0%, 100% {{ box-shadow: 0 0 0 3px rgba(34,197,94,0.2); }}
      50% {{ box-shadow: 0 0 0 6px rgba(34,197,94,0.08); }}
    }}

    /* Messages area */
    .fg-msgs {{
      flex: 1;
      overflow-y: auto;
      padding: 20px 18px 12px;
      display: flex;
      flex-direction: column;
      gap: 14px;
      background: #f8fafc;
      scroll-behavior: smooth;
    }}
    .fg-msgs::-webkit-scrollbar {{ width: 4px; }}
    .fg-msgs::-webkit-scrollbar-track {{ background: transparent; }}
    .fg-msgs::-webkit-scrollbar-thumb {{ background: #cbd5e1; border-radius: 2px; }}

    /* Messages */
    .fg-msg {{
      max-width: 88%;
      animation: fgMsgIn 0.3s ease;
    }}
    .fg-msg.fg-user {{ align-self: flex-end; }}
    .fg-msg.fg-bot {{ align-self: flex-start; }}
    @keyframes fgMsgIn {{
      from {{ opacity: 0; transform: translateY(8px); }}
      to {{ opacity: 1; transform: translateY(0); }}
    }}

    .fg-bubble {{
      padding: 10px 15px;
      border-radius: 16px;
      font-size: 13.5px;
      line-height: 1.6;
      word-wrap: break-word;
      overflow-wrap: break-word;
    }}
    .fg-user .fg-bubble {{
      background: linear-gradient(135deg, #2563eb, #3b82f6);
      color: white;
      border-bottom-right-radius: 4px;
    }}
    .fg-bot .fg-bubble {{
      background: white;
      color: #1e293b;
      border: 1px solid #e2e8f0;
      border-bottom-left-radius: 4px;
      box-shadow: 0 1px 3px rgba(0,0,0,0.04);
    }}

    .fg-msg-time {{
      font-size: 10px;
      color: #94a3b8;
      margin-top: 4px;
      padding: 0 4px;
    }}

    /* Markdown content */
    .fg-bubble strong {{ font-weight: 600; }}
    .fg-bubble em {{ font-style: italic; }}
    .fg-bubble code {{
      background: rgba(0,0,0,0.06);
      padding: 2px 6px;
      border-radius: 4px;
      font-size: 12px;
      font-family: 'SF Mono', 'Fira Code', monospace;
    }}
    .fg-user .fg-bubble code {{ background: rgba(255,255,255,0.15); color: inherit; }}
    .fg-bubble pre {{
      margin: 8px 0;
      background: #1e293b;
      border-radius: 8px;
      padding: 12px 14px;
      overflow-x: auto;
    }}
    .fg-bubble pre code {{
      background: none; padding: 0;
      color: #a5b4fc; font-size: 12px; line-height: 1.5;
    }}
    .fg-bubble ul {{ margin: 6px 0; padding-left: 20px; }}
    .fg-bubble li {{ margin-bottom: 3px; }}
    .fg-bubble table {{
      border-collapse: collapse; margin: 8px 0; width: 100%; font-size: 12px;
    }}
    .fg-bubble th, .fg-bubble td {{
      border: 1px solid #e2e8f0; padding: 6px 10px; text-align: left;
    }}
    .fg-bubble th {{ background: #f1f5f9; font-weight: 600; }}
    .fg-bubble a {{ color: #3b82f6; text-decoration: underline; }}

    /* Welcome message */
    .fg-welcome {{ text-align: center; padding: 10px 0; }}
    .fg-welcome .fg-welcome-icon {{ font-size: 40px; margin-bottom: 6px; }}
    .fg-welcome h3 {{ font-size: 16px; font-weight: 700; color: #1e293b; margin-bottom: 4px; }}
    .fg-welcome p {{ font-size: 13px; color: #64748b; line-height: 1.5; }}

    /* Typing indicator */
    .fg-typing-bubble {{
      display: flex; gap: 5px; align-items: center; padding: 14px 18px !important;
    }}
    .fg-typing-bubble span {{
      width: 7px; height: 7px; border-radius: 50%;
      background: #94a3b8; animation: fgDotBounce 1.4s infinite;
    }}
    .fg-typing-bubble span:nth-child(2) {{ animation-delay: 0.2s; }}
    .fg-typing-bubble span:nth-child(3) {{ animation-delay: 0.4s; }}
    @keyframes fgDotBounce {{
      0%, 80%, 100% {{ transform: translateY(0); }}
      40% {{ transform: translateY(-8px); }}
    }}

    /* Error card */
    .fg-error {{
      background: #fef2f2; border: 1px solid #fecaca;
      border-radius: 10px; padding: 12px 14px;
      display: flex; align-items: flex-start; gap: 10px;
      font-size: 13px; color: #991b1b; line-height: 1.5;
    }}
    .fg-error-icon {{ font-size: 16px; flex-shrink: 0; margin-top: 1px; }}

    /* Skeleton loading */
    .fg-skeleton {{
      display: flex; gap: 10px; align-items: flex-start;
    }}
    .fg-skeleton-avatar {{
      width: 32px; height: 32px; border-radius: 50%;
      background: #e2e8f0; flex-shrink: 0;
      animation: fgShimmer 1.5s infinite;
    }}
    .fg-skeleton-lines {{ flex: 1; display: flex; flex-direction: column; gap: 6px; }}
    .fg-skeleton-line {{
      height: 12px; border-radius: 6px; background: #e2e8f0;
      animation: fgShimmer 1.5s infinite;
    }}
    .fg-skeleton-line:last-child {{ width: 60%; }}
    @keyframes fgShimmer {{
      0% {{ opacity: 0.6; }}
      50% {{ opacity: 1; }}
      100% {{ opacity: 0.6; }}
    }}

    /* Suggested prompts */
    .fg-prompts {{
      display: flex; flex-wrap: wrap; gap: 6px;
      padding: 0 18px 10px; flex-shrink: 0;
    }}
    .fg-chip {{
      background: #f1f5f9; border: 1px solid #e2e8f0;
      border-radius: 16px; padding: 5px 12px;
      font-size: 11.5px; color: #475569;
      cursor: pointer; transition: all 0.15s;
      white-space: nowrap; font-family: inherit;
      margin: 0; width: auto;
    }}
    .fg-chip:hover {{ background: #e0e7ff; border-color: #818cf8; color: #4338ca; }}
    .fg-chip:active {{ transform: scale(0.96); }}

    /* Input area */
    .fg-foot {{
      display: flex; gap: 8px;
      padding: 10px 16px 16px;
      border-top: 1px solid #e2e8f0;
      background: white;
      align-items: flex-end;
      flex-shrink: 0;
    }}
    .fg-input-wrap {{
      flex: 1; position: relative; display: flex; align-items: flex-end;
    }}
    .fg-input-wrap textarea {{
      width: 100%;
      min-height: 42px;
      max-height: 100px;
      border: 1.5px solid #e2e8f0;
      border-radius: 12px;
      padding: 10px 14px;
      font-size: 13px;
      font-family: inherit;
      line-height: 1.5;
      resize: none;
      outline: none;
      box-sizing: border-box;
      transition: border-color 0.15s;
      background: #f8fafc;
    }}
    .fg-input-wrap textarea:focus {{
      border-color: #6366f1;
      background: white;
      box-shadow: 0 0 0 3px rgba(99,102,241,0.1);
    }}
    .fg-input-wrap textarea::placeholder {{ color: #94a3b8; }}

    .fg-send-btn {{
      width: 42px; height: 42px;
      border-radius: 12px;
      border: none;
      background: linear-gradient(135deg, #6366f1, #8b5cf6);
      color: white;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 18px;
      flex-shrink: 0;
      transition: all 0.15s;
      margin: 0;
    }}
    .fg-send-btn:hover {{ transform: scale(1.04); box-shadow: 0 4px 14px rgba(99,102,241,0.35); }}
    .fg-send-btn:active {{ transform: scale(0.95); }}
    .fg-send-btn:disabled {{ background: #cbd5e1; cursor: not-allowed; transform: none; box-shadow: none; }}

    /* Spinner */
    .fg-spinner {{
      width: 18px; height: 18px;
      border: 2.5px solid rgba(255,255,255,0.3);
      border-top-color: white;
      border-radius: 50%;
      animation: fgSpin 0.6s linear infinite;
    }}
    @keyframes fgSpin {{ to {{ transform: rotate(360deg); }} }}

    /* Responsive */
    @media (max-width: 1200px) {{
      .grid {{ grid-template-columns: repeat(2, 1fr); }}
    }}
    @media (max-width: 1024px) {{
      .fg-panel {{ width: 380px; right: 16px; top: 16px; height: calc(100vh - 32px); }}
    }}
    @media (max-width: 768px) {{
      .grid {{ grid-template-columns: repeat(2, 1fr); padding: 16px 16px 0; }}
      .section {{ padding: 16px; }}
      .header {{ padding: 16px; flex-direction: column; gap: 8px; text-align: center; }}
      .two-col {{ grid-template-columns: 1fr; }}
      .three-col {{ grid-template-columns: 1fr; }}
      .header h1 {{ font-size: 18px; }}
      table {{ font-size: 12px; }}
      th, td {{ padding: 6px 8px; }}
    }}
    @media (max-width: 640px) {{
      .grid {{ grid-template-columns: 1fr; }}
      .fg-panel {{ width: 100%; right: 0; top: 0; height: 100vh; max-height: none; border-radius: 0; }}
      .fg-btn {{ bottom: 16px; right: 16px; width: 50px; height: 50px; font-size: 22px; }}
    }}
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

  <!-- COMPLETE DEPOSITS -->
  <div class="section">
    <div class="card">
      <h2 style="font-size:14px;font-weight:600;margin-bottom:12px;color:#374151">Complete Deposits</h2>
      <table>
        <thead><tr><th>Transaction ID</th><th>Account</th><th>Amount</th><th>Status</th><th>Time</th></tr></thead>
        <tbody>
          {deposit_rows if deposit_rows else '<tr><td colspan="5" style="color:#6b7280;text-align:center;padding:20px">No completed deposits yet</td></tr>'}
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

  <!-- FinanceGPT Chat Widget -->
  <button class="fg-btn" id="fg-btn" onclick="toggleChat()" aria-label="Open AI Assistant">✨</button>
  <div class="fg-panel" id="fg-panel" role="dialog" aria-label="FinanceGPT AI Assistant">
    <div class="fg-head">
      <div class="fg-head-icon">🤖</div>
      <div class="fg-head-info">
        <div class="fg-head-title">
          FinanceGPT
          <span class="fg-status-dot"></span>
        </div>
        <div class="fg-head-subtitle">AI Banking Assistant</div>
      </div>
      <div class="fg-head-actions">
        <button class="fg-head-btn" onclick="toggleChat()" aria-label="Minimize" title="Minimize">─</button>
        <button class="fg-head-btn" onclick="closeChat()" aria-label="Close" title="Close">✕</button>
      </div>
    </div>
    <div class="fg-msgs" id="fg-msgs">
      <div class="fg-welcome" id="fg-welcome">
        <div class="fg-welcome-icon">👋</div>
        <h3>Hello, I'm FinanceGPT</h3>
        <p>I can answer questions about:<br>
        Accounts · Transactions · Balances ·<br>
        Fraud Alerts · Analytics</p>
        <p style="font-size:12px;color:#94a3b8;margin-top:8px">Ask me anything about your bank pipeline.</p>
      </div>
    </div>
    <div class="fg-prompts" id="fg-prompts">
      <button class="fg-chip" onclick="fgAskSuggested('Show total deposits today')">💰 Total deposits today</button>
      <button class="fg-chip" onclick="fgAskSuggested('Which account has the highest balance?')">🏆 Highest balance</button>
      <button class="fg-chip" onclick="fgAskSuggested('Show me recent transfers')">🔄 Recent transfers</button>
      <button class="fg-chip" onclick="fgAskSuggested('Detect suspicious activity')">🚨 Detect suspicious</button>
      <button class="fg-chip" onclick="fgAskSuggested('Give me a full customer summary')">📊 Customer summary</button>
    </div>
    <div class="fg-foot">
      <div class="fg-input-wrap">
        <textarea id="fg-input" placeholder="Ask about balances, transactions, fraud alerts..." rows="1" onkeydown="fgKey(event)"></textarea>
      </div>
      <button class="fg-send-btn" id="fg-send-btn" onclick="fgSend()" aria-label="Send message">
        <span id="fg-send-icon">➤</span>
        <span class="fg-spinner" id="fg-spinner" style="display:none"></span>
      </button>
    </div>
  </div>

  <script>
    const API = 'http://localhost:8000';
    const FG_API = 'http://localhost:5001';

    // ─── FinanceGPT Chat Widget ──────────────────────────────────────────────
    let fgHistory = [];
    let fgLoading = false;
    let fgAbort = null;

    function toggleChat() {{
      const p = document.getElementById('fg-panel');
      const b = document.getElementById('fg-btn');
      p.classList.toggle('open');
      b.style.display = p.classList.contains('open') ? 'none' : 'flex';
      if (p.classList.contains('open')) {{
        document.getElementById('fg-input').focus();
      }}
    }}

    function closeChat() {{
      const p = document.getElementById('fg-panel');
      const b = document.getElementById('fg-btn');
      p.classList.remove('open');
      b.style.display = 'flex';
    }}

    function fgEscape(t) {{
      return String(t)
        .replace(/&/g,'&amp;')
        .replace(/</g,'&lt;')
        .replace(/>/g,'&gt;')
        .replace(/"/g,'&quot;');
    }}

    function fgRenderMarkdown(text) {{
      let html = fgEscape(text);
      html = html.replace(/```([\\s\\S]*?)```/g, '<pre><code>$1</code></pre>');
      html = html.replace(/`([^`]+)`/g, '<code>$1</code>');
      html = html.replace(/\\*\\*([^*]+)\\*\\*/g, '<strong>$1</strong>');
      html = html.replace(/\\*([^*]+)\\*/g, '<em>$1</em>');
      html = html.replace(/^- (.+)$/gm, '• $1<br>');
      html = html.replace(/\\n/g, '<br>');
      return html;
    }}

    function fgNow() {{
      return new Date().toLocaleTimeString([], {{hour:'2-digit',minute:'2-digit'}});
    }}

    function removeWelcome() {{
      const w = document.getElementById('fg-welcome');
      if (w) w.remove();
    }}

    function scrollToBottom() {{
      const area = document.getElementById('fg-msgs');
      setTimeout(function() {{ area.scrollTop = area.scrollHeight; }}, 50);
    }}

    function fgAddMsg(text, role) {{
      removeWelcome();
      const area = document.getElementById('fg-msgs');
      const d = document.createElement('div');
      d.className = 'fg-msg fg-' + role;
      const rendered = role === 'bot' ? fgRenderMarkdown(text) : fgEscape(text).replace(/\\n/g,'<br>');
      d.innerHTML = '<div class="fg-bubble">' + rendered + '</div>' +
        '<div class="fg-msg-time">' + fgNow() + '</div>';
      area.appendChild(d);
      scrollToBottom();
    }}

    function fgTyping(on) {{
      const area = document.getElementById('fg-msgs');
      const existing = document.getElementById('fg-typing');
      if (existing) existing.remove();
      if (!on) return;
      const d = document.createElement('div');
      d.id = 'fg-typing';
      d.className = 'fg-msg fg-bot';
      d.innerHTML = '<div class="fg-bubble fg-typing-bubble"><span></span><span></span><span></span></div>';
      area.appendChild(d);
      scrollToBottom();
    }}

    function fgShowError(msg) {{
      removeWelcome();
      const area = document.getElementById('fg-msgs');
      const d = document.createElement('div');
      d.className = 'fg-msg fg-bot';
      d.innerHTML = '<div class="fg-error"><span class="fg-error-icon">⚠️</span><span>' + fgEscape(msg) + '</span></div>';
      area.appendChild(d);
      scrollToBottom();
    }}

    function fgShowSkeleton() {{
      removeWelcome();
      const area = document.getElementById('fg-msgs');
      const d = document.createElement('div');
      d.id = 'fg-skeleton';
      d.className = 'fg-msg fg-bot';
      d.innerHTML = '<div class="fg-skeleton">' +
        '<div class="fg-skeleton-avatar"></div>' +
        '<div class="fg-skeleton-lines">' +
        '<div class="fg-skeleton-line"></div>' +
        '<div class="fg-skeleton-line"></div>' +
        '<div class="fg-skeleton-line"></div>' +
        '</div></div>';
      area.appendChild(d);
      scrollToBottom();
    }}

    function fgRemoveSkeleton() {{
      const s = document.getElementById('fg-skeleton');
      if (s) s.remove();
    }}

    function fgAskSuggested(q) {{
      document.getElementById('fg-input').value = q;
      fgSend();
    }}

    async function fgSend() {{
      if (fgLoading) return;
      const inp = document.getElementById('fg-input');
      const msg = inp.value.trim();
      if (!msg) return;
      inp.value = '';
      inp.style.height = 'auto';
      fgAddMsg(msg, 'user');
      fgShowSkeleton();
      fgLoading = true;
      document.getElementById('fg-send-btn').disabled = true;
      document.getElementById('fg-send-icon').style.display = 'none';
      document.getElementById('fg-spinner').style.display = 'inline-block';
      fgAbort = new AbortController();
      try {{
        const r = await fetch(FG_API + '/chat', {{
          method: 'POST',
          headers: {{'Content-Type': 'application/json'}},
          body: JSON.stringify({{message: msg, history: fgHistory}}),
          signal: fgAbort.signal,
        }});
        const d = await r.json();
        fgRemoveSkeleton();
        if (d.error) {{
          fgShowError('I encountered an error processing your question. Please try again.');
        }} else {{
          fgAddMsg(d.answer, 'bot');
        }}
        fgHistory.push({{role:'user',content:msg}},{{role:'assistant',content:d.answer}});
        if (fgHistory.length > 12) fgHistory = fgHistory.slice(-12);
      }} catch(e) {{
        fgRemoveSkeleton();
        if (e.name !== 'AbortError') {{
          fgShowError('Unable to reach FinanceGPT. Make sure the service is running on port 5001.');
        }}
      }}
      fgLoading = false;
      document.getElementById('fg-send-btn').disabled = false;
      document.getElementById('fg-send-icon').style.display = 'inline';
      document.getElementById('fg-spinner').style.display = 'none';
    }}

    function fgKey(e) {{
      const inp = document.getElementById('fg-input');
      if (e.key === 'Enter' && !e.shiftKey) {{
        e.preventDefault();
        fgSend();
      }}
      setTimeout(function() {{
        inp.style.height = 'auto';
        inp.style.height = Math.min(inp.scrollHeight, 100) + 'px';
      }}, 0);
    }}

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