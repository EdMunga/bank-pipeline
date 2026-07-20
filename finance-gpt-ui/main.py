import httpx
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
 
app = FastAPI()
FINANCE_GPT = "http://finance-gpt:5001"
 
 
@app.get("/", response_class=HTMLResponse)
async def chat_ui():
    try:
        async with httpx.AsyncClient() as client:
            r = await client.get(f"{FINANCE_GPT}/suggestions", timeout=3.0)
            suggestions = r.json().get("suggestions", [])
    except Exception:
        suggestions = [
            "What is the current balance of ACC-001?",
            "Which account has the highest balance?",
            "Show me all fraud alerts from today",
            "How many transactions were completed this week?",
            "Which account had the most transfers?",
            "Show me all failed transfers",
            "What was the total deposit amount today?",
            "Which accounts have HIGH risk fraud alerts?",
        ]
 
    account_chips = [s for s in suggestions if "balance" in s.lower() or "account" in s.lower()]
    txn_chips = [s for s in suggestions if "transfer" in s.lower() or "transaction" in s.lower() or "deposit" in s.lower()]
    fraud_chips = [s for s in suggestions if "fraud" in s.lower() or "risk" in s.lower() or "alert" in s.lower()]
 
    def make_chips(items, color):
        return "".join(f'<button class="chip chip-{color}" onclick="askQuestion(`{s}`)">{s}</button>' for s in items)
 
    return f"""<!DOCTYPE html>
<html>
<head>
  <title>FinanceGPT</title>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    *{{box-sizing:border-box;margin:0;padding:0}}
    body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#0f172a;color:#e2e8f0;height:100vh;display:flex;flex-direction:column;overflow:hidden}}
 
    /* Layout */
    .app{{display:flex;flex:1;overflow:hidden}}
 
    /* Sidebar */
    .sidebar{{width:260px;background:#1e293b;border-right:1px solid #334155;display:flex;flex-direction:column;transition:width 0.2s;flex-shrink:0}}
    .sidebar.collapsed{{width:0;overflow:hidden}}
    .sidebar-inner{{padding:16px;display:flex;flex-direction:column;gap:16px;height:100%;overflow-y:auto;min-width:260px}}
    .new-chat-btn{{background:#8b5cf6;color:white;border:none;border-radius:10px;padding:10px 14px;font-size:13px;font-weight:500;cursor:pointer;display:flex;align-items:center;gap:8px;width:100%}}
    .new-chat-btn:hover{{background:#7c3aed}}
    .sidebar-section{{display:flex;flex-direction:column;gap:6px}}
    .sidebar-label{{font-size:10px;font-weight:600;color:#475569;text-transform:uppercase;letter-spacing:0.08em;padding:0 4px}}
    .quick-action{{background:none;border:none;color:#94a3b8;font-size:12px;padding:7px 10px;border-radius:7px;cursor:pointer;text-align:left;display:flex;align-items:center;gap:8px;width:100%}}
    .quick-action:hover{{background:#0f172a;color:#e2e8f0}}
    .quick-action .qa-icon{{font-size:14px;width:20px;text-align:center}}
    .status-row{{display:flex;align-items:center;justify-content:space-between;padding:5px 4px;font-size:12px;color:#64748b}}
    .status-dot{{width:7px;height:7px;border-radius:50%;background:#22c55e}}
    .status-dot.warn{{background:#f59e0b}}
 
    /* Header */
    .header{{background:#1e293b;border-bottom:1px solid #334155;padding:12px 20px;display:flex;align-items:center;gap:12px;flex-shrink:0}}
    .toggle-btn{{background:none;border:none;color:#64748b;cursor:pointer;font-size:20px;padding:4px;border-radius:6px;display:flex;align-items:center}}
    .toggle-btn:hover{{background:#0f172a;color:#e2e8f0}}
    .header-icon{{font-size:26px}}
    .header-info .title{{font-size:17px;font-weight:700;color:#f1f5f9}}
    .header-info .sub{{font-size:11px;color:#64748b;margin-top:1px}}
    .model-badge{{background:#1e1b4b;border:1px solid #4c1d95;color:#a78bfa;font-size:10px;padding:3px 8px;border-radius:20px;margin-left:8px}}
    .header-actions{{margin-left:auto;display:flex;align-items:center;gap:8px}}
    .hdr-btn{{background:none;border:1px solid #334155;color:#64748b;border-radius:8px;padding:6px 10px;font-size:12px;cursor:pointer;display:flex;align-items:center;gap:5px}}
    .hdr-btn:hover{{border-color:#8b5cf6;color:#a78bfa}}
    .live-dot{{width:8px;height:8px;border-radius:50%;background:#22c55e;animation:pulse 2s infinite}}
    .live-text{{font-size:12px;color:#22c55e;font-weight:500}}
    @keyframes pulse{{0%,100%{{opacity:1}}50%{{opacity:0.4}}}}
 
    /* Main */
    .main{{flex:1;display:flex;flex-direction:column;overflow:hidden}}
 
    /* Chat */
    .chat-area{{flex:1;overflow-y:auto;padding:24px 28px;display:flex;flex-direction:column;gap:18px}}
    .chat-area::-webkit-scrollbar{{width:4px}}
    .chat-area::-webkit-scrollbar-track{{background:transparent}}
    .chat-area::-webkit-scrollbar-thumb{{background:#334155;border-radius:2px}}
 
    /* Messages */
    .msg{{display:flex;gap:10px;max-width:82%}}
    .msg.user{{align-self:flex-end;flex-direction:row-reverse}}
    .msg.assistant{{align-self:flex-start}}
    .avatar{{width:34px;height:34px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:16px;flex-shrink:0}}
    .avatar.user{{background:#3b82f6}}
    .avatar.assistant{{background:#8b5cf6}}
    .msg-content{{display:flex;flex-direction:column;gap:6px}}
    .bubble{{padding:11px 15px;border-radius:16px;font-size:14px;line-height:1.65}}
    .bubble.user{{background:#3b82f6;color:white;border-bottom-right-radius:4px}}
    .bubble.assistant{{background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-bottom-left-radius:4px;position:relative}}
    .msg-actions{{display:flex;gap:6px;align-items:center}}
    .msg-time{{font-size:11px;color:#475569}}
    .copy-btn{{background:none;border:1px solid #334155;color:#64748b;border-radius:6px;padding:3px 8px;font-size:11px;cursor:pointer;display:flex;align-items:center;gap:4px}}
    .copy-btn:hover{{border-color:#8b5cf6;color:#a78bfa}}
    .copy-btn.copied{{border-color:#22c55e;color:#22c55e}}
 
    /* SQL */
    .sql-badge{{margin-top:4px}}
    .sql-toggle{{font-size:11px;color:#64748b;cursor:pointer;background:none;border:1px solid #334155;padding:3px 10px;border-radius:20px}}
    .sql-toggle:hover{{border-color:#8b5cf6;color:#8b5cf6}}
    .sql-block{{display:none;margin-top:6px;background:#0f172a;border:1px solid #334155;border-radius:8px;padding:10px;font-family:monospace;font-size:12px;color:#a78bfa;white-space:pre-wrap;word-break:break-all}}
 
    /* Table */
    .data-table{{margin-top:8px;overflow-x:auto;border-radius:8px;border:1px solid #334155}}
    .data-table table{{width:100%;border-collapse:collapse;font-size:12px}}
    .data-table th{{background:#0f172a;color:#64748b;padding:7px 10px;text-align:left;text-transform:uppercase;font-size:10px;letter-spacing:0.05em;border-bottom:1px solid #334155}}
    .data-table td{{padding:7px 10px;border-bottom:1px solid #1e293b;color:#cbd5e1}}
    .data-table tr:last-child td{{border-bottom:none}}
    .data-table tr:nth-child(even) td{{background:rgba(15,23,42,0.4)}}
 
    /* Typing */
    .typing{{display:flex;gap:4px;align-items:center;padding:12px 15px;background:#1e293b;border:1px solid #334155;border-radius:16px;border-bottom-left-radius:4px;width:fit-content}}
    .typing span{{width:7px;height:7px;border-radius:50%;background:#64748b;animation:bounce 1.2s infinite}}
    .typing span:nth-child(2){{animation-delay:0.2s}}
    .typing span:nth-child(3){{animation-delay:0.4s}}
    @keyframes bounce{{0%,60%,100%{{transform:translateY(0)}}30%{{transform:translateY(-6px)}}}}
 
    /* Welcome */
    .welcome{{text-align:center;padding:32px 20px;max-width:720px;margin:0 auto;width:100%}}
    .welcome h2{{font-size:24px;font-weight:700;color:#f1f5f9;margin-bottom:6px}}
    .welcome p{{font-size:14px;color:#64748b;margin-bottom:28px}}
    .chip-section{{margin-bottom:16px;text-align:left}}
    .chip-section-label{{font-size:11px;font-weight:600;color:#64748b;text-transform:uppercase;letter-spacing:0.06em;margin-bottom:8px;display:flex;align-items:center;gap:6px}}
    .chip-row{{display:flex;flex-wrap:wrap;gap:7px}}
    .chip{{padding:7px 14px;border-radius:20px;font-size:12px;cursor:pointer;border:1px solid;transition:all 0.15s}}
    .chip-green{{background:#052e16;border-color:#166534;color:#86efac}}.chip-green:hover{{background:#166534;color:#dcfce7}}
    .chip-blue{{background:#1e3a5f;border-color:#1d4ed8;color:#93c5fd}}.chip-blue:hover{{background:#1d4ed8;color:#dbeafe}}
    .chip-red{{background:#450a0a;border-color:#991b1b;color:#fca5a5}}.chip-red:hover{{background:#991b1b;color:#fee2e2}}
 
    /* Toolbar */
    .toolbar{{display:flex;gap:7px;padding:10px 20px 0;flex-wrap:wrap}}
    .tool-btn{{background:#1e293b;border:1px solid #334155;color:#94a3b8;border-radius:8px;padding:6px 12px;font-size:12px;cursor:pointer;display:flex;align-items:center;gap:6px;transition:all 0.15s}}
    .tool-btn:hover{{border-color:#8b5cf6;color:#c4b5fd;background:#1e1b4b}}
 
    /* Input area */
    .input-area{{background:#1e293b;border-top:1px solid #334155;padding:12px 20px 16px}}
    .input-row{{display:flex;gap:10px;max-width:100%;align-items:flex-end}}
    .input-wrap{{flex:1;position:relative}}
    .input-box{{width:100%;background:#0f172a;border:1px solid #334155;border-radius:12px;padding:11px 44px 11px 14px;color:#e2e8f0;font-size:14px;outline:none;resize:none;font-family:inherit;max-height:120px;line-height:1.5}}
    .input-box:focus{{border-color:#8b5cf6}}
    .input-box::placeholder{{color:#475569}}
    .char-count{{position:absolute;bottom:10px;right:12px;font-size:11px;color:#475569}}
    .send-btn{{background:#8b5cf6;color:white;border:none;border-radius:12px;padding:11px 18px;cursor:pointer;font-size:16px;flex-shrink:0;transition:background 0.15s;height:44px;display:flex;align-items:center}}
    .send-btn:hover{{background:#7c3aed}}
    .send-btn:disabled{{background:#334155;cursor:not-allowed}}
    .stop-btn{{background:#ef4444;color:white;border:none;border-radius:12px;padding:11px 18px;cursor:pointer;font-size:12px;font-weight:500;flex-shrink:0;height:44px;display:flex;align-items:center;gap:6px}}
    .stop-btn:hover{{background:#dc2626}}
  </style>
</head>
<body>
 
<div class="header">
  <button class="toggle-btn" onclick="toggleSidebar()" aria-label="Toggle sidebar">&#9776;</button>
  <div class="header-icon">🤖</div>
  <div class="header-info">
    <div class="title">FinanceGPT <span class="model-badge">LLaMA 3 · 70B</span></div>
    <div class="sub">AI assistant · Bank Pipeline Intelligence</div>
  </div>
  <div class="header-actions">
    <button class="hdr-btn" onclick="exportChat()">&#8659; Export</button>
    <button class="hdr-btn" onclick="clearChat()">&#128465; Clear</button>
    <div class="live-dot"></div>
    <span class="live-text">Live</span>
  </div>
</div>
 
<div class="app">
 
  <!-- SIDEBAR -->
  <div class="sidebar" id="sidebar">
    <div class="sidebar-inner">
      <button class="new-chat-btn" onclick="clearChat()">+ New Chat</button>
 
      <div class="sidebar-section">
        <div class="sidebar-label">Quick actions</div>
        <button class="quick-action" onclick="askQuestion('Give me a full analytics summary of all accounts and transactions')">
          <span class="qa-icon">📊</span> Analytics summary
        </button>
        <button class="quick-action" onclick="askQuestion('Show me all fraud alerts ordered by risk level')">
          <span class="qa-icon">🚨</span> Fraud report
        </button>
        <button class="quick-action" onclick="askQuestion('Show me all account balances')">
          <span class="qa-icon">💰</span> All balances
        </button>
        <button class="quick-action" onclick="askQuestion('Show me the last 10 transactions')">
          <span class="qa-icon">📋</span> Recent activity
        </button>
        <button class="quick-action" onclick="askQuestion('Show me all failed transfers and why they failed')">
          <span class="qa-icon">❌</span> Failed transfers
        </button>
        <button class="quick-action" onclick="askQuestion('Which account has sent the most money in transfers?')">
          <span class="qa-icon">🏆</span> Top sender
        </button>
      </div>
 
      <div class="sidebar-section">
        <div class="sidebar-label">Pipeline status</div>
        <div class="status-row"><span>API Gateway</span><div class="status-dot"></div></div>
        <div class="status-row"><span>Kafka</span><div class="status-dot"></div></div>
        <div class="status-row"><span>Redis</span><div class="status-dot"></div></div>
        <div class="status-row"><span>PostgreSQL</span><div class="status-dot"></div></div>
        <div class="status-row"><span>Fraud Service</span><div class="status-dot"></div></div>
        <div class="status-row"><span>Analytics API</span><div class="status-dot"></div></div>
      </div>
    </div>
  </div>
 
  <!-- MAIN -->
  <div class="main">
    <div class="chat-area" id="chatArea">
      <div class="welcome" id="welcome">
        <h2>Ask anything about your bank pipeline</h2>
        <p>Powered by LLaMA 3 · Queries your live PostgreSQL database in real time</p>
 
        <div class="chip-section">
          <div class="chip-section-label">💰 Accounts</div>
          <div class="chip-row">{make_chips(account_chips or ["What is the current balance of ACC-001?", "Which account has the highest balance?", "Show me all account balances"], "green")}</div>
        </div>
        <div class="chip-section">
          <div class="chip-section-label">🔄 Transactions</div>
          <div class="chip-row">{make_chips(txn_chips or ["Show me all failed transfers", "How many transactions were completed this week?", "What was the total deposit amount today?"], "blue")}</div>
        </div>
        <div class="chip-section">
          <div class="chip-section-label">🚨 Fraud & Risk</div>
          <div class="chip-row">{make_chips(fraud_chips or ["Show me all fraud alerts from today", "Which accounts have HIGH risk fraud alerts?"], "red")}</div>
        </div>
      </div>
    </div>
 
    <!-- TOOLBAR -->
    <div class="toolbar">
      <button class="tool-btn" onclick="askQuestion('Give me a full analytics summary of all accounts and transactions')">📊 Analytics</button>
      <button class="tool-btn" onclick="askQuestion('Show me all fraud alerts ordered by risk level')">🚨 Fraud Report</button>
      <button class="tool-btn" onclick="askQuestion('Show me all account balances')">💰 Balances</button>
      <button class="tool-btn" onclick="askQuestion('Show me the last 10 transactions')">📋 Recent Activity</button>
      <button class="tool-btn" onclick="askQuestion('Show me all failed transfers')">❌ Failed</button>
    </div>
 
    <!-- INPUT -->
    <div class="input-area">
      <div class="input-row">
        <div class="input-wrap">
          <textarea class="input-box" id="inputBox" placeholder="Ask a question about your bank pipeline..."
            rows="1" maxlength="500"
            onkeydown="handleKey(event)"
            oninput="autoResize(this);updateCount()"></textarea>
          <span class="char-count" id="charCount">0/500</span>
        </div>
        <button class="send-btn" id="sendBtn" onclick="sendMessage()">&#9658;</button>
        <button class="stop-btn" id="stopBtn" style="display:none" onclick="stopResponse()">&#9632; Stop</button>
      </div>
    </div>
  </div>
</div>
 
<script>
  let history = [];
  let isLoading = false;
  let abortController = null;
 
  function toggleSidebar() {{
    document.getElementById('sidebar').classList.toggle('collapsed');
  }}
 
  function updateCount() {{
    const v = document.getElementById('inputBox').value.length;
    const el = document.getElementById('charCount');
    el.textContent = v + '/500';
    el.style.color = v > 450 ? '#ef4444' : '#475569';
  }}
 
  function autoResize(el) {{
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 120) + 'px';
  }}
 
  function handleKey(e) {{
    if (e.key === 'Enter' && !e.shiftKey) {{ e.preventDefault(); sendMessage(); }}
  }}
 
  function askQuestion(q) {{
    document.getElementById('inputBox').value = q;
    updateCount();
    sendMessage();
  }}
 
  function scrollToBottom() {{
    const a = document.getElementById('chatArea');
    a.scrollTop = a.scrollHeight;
  }}
 
  function removeWelcome() {{
    const w = document.getElementById('welcome');
    if (w) w.remove();
  }}
 
  function now() {{
    return new Date().toLocaleTimeString([], {{hour:'2-digit',minute:'2-digit'}});
  }}
 
  function escapeHtml(t) {{
    return String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  }}
 
  function addUserMessage(text) {{
    removeWelcome();
    const div = document.createElement('div');
    div.className = 'msg user';
    div.innerHTML = `
      <div class="avatar user">👤</div>
      <div class="msg-content">
        <div class="bubble user">${{escapeHtml(text)}}</div>
        <div class="msg-actions" style="justify-content:flex-end"><span class="msg-time">${{now()}}</span></div>
      </div>`;
    document.getElementById('chatArea').appendChild(div);
    scrollToBottom();
  }}
 
  function addTypingIndicator() {{
    const div = document.createElement('div');
    div.className = 'msg assistant';
    div.id = 'typing';
    div.innerHTML = `<div class="avatar assistant">🤖</div><div class="typing"><span></span><span></span><span></span></div>`;
    document.getElementById('chatArea').appendChild(div);
    scrollToBottom();
  }}
 
  function removeTypingIndicator() {{
    const t = document.getElementById('typing');
    if (t) t.remove();
  }}
 
  function buildTable(data) {{
    if (!data || data.length === 0) return '';
    const keys = Object.keys(data[0]);
    let html = '<div class="data-table"><table><thead><tr>';
    keys.forEach(k => html += `<th>${{k}}</th>`);
    html += '</tr></thead><tbody>';
    data.slice(0, 20).forEach(row => {{
      html += '<tr>';
      keys.forEach(k => html += `<td>${{row[k] ?? '—'}}</td>`);
      html += '</tr>';
    }});
    html += '</tbody></table></div>';
    return html;
  }}
 
  function copyText(text, btn) {{
    navigator.clipboard.writeText(text).then(() => {{
      btn.textContent = '✓ Copied';
      btn.classList.add('copied');
      setTimeout(() => {{ btn.textContent = '⎘ Copy'; btn.classList.remove('copied'); }}, 2000);
    }});
  }}
 
  function addAssistantMessage(answer, sqlUsed, data) {{
    const id = 'msg_' + Date.now();
    const div = document.createElement('div');
    div.className = 'msg assistant';
    div.id = id;
 
    let sqlHtml = '';
    if (sqlUsed) {{
      const sid = 'sql_' + Date.now();
      sqlHtml = `<div class="sql-badge">
        <button class="sql-toggle" onclick="toggleSql('${{sid}}')">🔍 View SQL query</button>
        <div class="sql-block" id="${{sid}}">${{escapeHtml(sqlUsed)}}</div>
      </div>`;
    }}
 
    const tableHtml = data && data.length > 2 ? buildTable(data) : '';
    const plainAnswer = answer;
 
    div.innerHTML = `
      <div class="avatar assistant">🤖</div>
      <div class="msg-content" style="max-width:100%">
        <div class="bubble assistant">${{answer.replace(/\\n/g,'<br>')}}</div>
        <div class="msg-actions">
          <span class="msg-time">${{now()}}</span>
          <button class="copy-btn" onclick="copyText(\`${{plainAnswer.replace(/`/g,"'")}}\`, this)">⎘ Copy</button>
        </div>
        ${{sqlHtml}}
        ${{tableHtml}}
      </div>`;
    document.getElementById('chatArea').appendChild(div);
    scrollToBottom();
  }}
 
  function toggleSql(id) {{
    const el = document.getElementById(id);
    el.style.display = el.style.display === 'block' ? 'none' : 'block';
  }}
 
  function stopResponse() {{
    if (abortController) abortController.abort();
    removeTypingIndicator();
    addAssistantMessage('Response stopped.', null, null);
    setLoading(false);
  }}
 
  function setLoading(val) {{
    isLoading = val;
    document.getElementById('sendBtn').style.display = val ? 'none' : 'flex';
    document.getElementById('stopBtn').style.display = val ? 'flex' : 'none';
  }}
 
  async function sendMessage() {{
    if (isLoading) return;
    const input = document.getElementById('inputBox');
    const message = input.value.trim();
    if (!message) return;
 
    input.value = '';
    input.style.height = 'auto';
    updateCount();
    setLoading(true);
 
    addUserMessage(message);
    addTypingIndicator();
 
    abortController = new AbortController();
 
    try {{
      const response = await fetch('http://localhost:5001/chat', {{
        method: 'POST',
        headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{message, history}}),
        signal: abortController.signal,
      }});
 
      const data = await response.json();
      removeTypingIndicator();
      addAssistantMessage(data.answer, data.sql_used, data.data);
      history.push({{role:'user',content:message}});
      history.push({{role:'assistant',content:data.answer}});
      if (history.length > 12) history = history.slice(-12);
    }} catch(e) {{
      removeTypingIndicator();
      if (e.name !== 'AbortError') {{
        addAssistantMessage('Network error — make sure the FinanceGPT service is running.', null, null);
      }}
    }}
 
    setLoading(false);
    input.focus();
  }}
 
  function clearChat() {{
    history = [];
    const area = document.getElementById('chatArea');
    area.innerHTML = `<div class="welcome" id="welcome">
      <h2>Ask anything about your bank pipeline</h2>
      <p>Powered by LLaMA 3 · Queries your live PostgreSQL database in real time</p>
      <div class="chip-section">
        <div class="chip-section-label">💰 Accounts</div>
        <div class="chip-row">
          <button class="chip chip-green" onclick="askQuestion('What is the current balance of ACC-001?')">What is the current balance of ACC-001?</button>
          <button class="chip chip-green" onclick="askQuestion('Which account has the highest balance?')">Which account has the highest balance?</button>
          <button class="chip chip-green" onclick="askQuestion('Show me all account balances')">Show me all account balances</button>
        </div>
      </div>
      <div class="chip-section">
        <div class="chip-section-label">🔄 Transactions</div>
        <div class="chip-row">
          <button class="chip chip-blue" onclick="askQuestion('Show me all failed transfers')">Show me all failed transfers</button>
          <button class="chip chip-blue" onclick="askQuestion('How many transactions were completed this week?')">How many transactions were completed this week?</button>
        </div>
      </div>
      <div class="chip-section">
        <div class="chip-section-label">🚨 Fraud & Risk</div>
        <div class="chip-row">
          <button class="chip chip-red" onclick="askQuestion('Show me all fraud alerts from today')">Show me all fraud alerts from today</button>
          <button class="chip chip-red" onclick="askQuestion('Which accounts have HIGH risk fraud alerts?')">Which accounts have HIGH risk fraud alerts?</button>
        </div>
      </div>
    </div>`;
  }}
 
  function exportChat() {{
    if (history.length === 0) {{ alert('No chat history to export.'); return; }}
    let text = 'FinanceGPT Chat Export\\n' + new Date().toLocaleString() + '\\n\\n';
    history.forEach(m => {{ text += (m.role === 'user' ? 'You: ' : 'FinanceGPT: ') + m.content + '\\n\\n'; }});
    const blob = new Blob([text], {{type:'text/plain'}});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'financegpt-chat-' + Date.now() + '.txt';
    a.click();
  }}
</script>
</body>
</html>"""
