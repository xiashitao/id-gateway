"""网关登录页 —— 自包含 HTML。密码 / 验证码登录 + 注册，成功后回跳。"""
import html
import json


def render_login_page(redirect: str, google_enabled: bool) -> str:
    # redirect 已在上游做过白名单校验，这里再转义防注入。
    redirect_js = json.dumps(redirect)
    redirect_attr = html.escape(redirect, quote=True)
    google_html = (
        '<button type="button" class="google" id="googleBtn">使用 Google 登录</button>'
        if google_enabled else ""
    )
    return f"""<!doctype html>
<html lang="zh">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>登录 · xsticq</title>
<style>
  :root {{ --brand:#3b6ef5; --brand-deep:#2b55d6; --ink:#1a1d24; --ink-2:#4a5160;
    --line:#e6e8ee; --bg:#f6f7f9; --muted:#8a91a0; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",
    "PingFang SC","Microsoft YaHei",sans-serif; background:var(--bg); color:var(--ink);
    min-height:100vh; display:grid; place-items:center; }}
  .card {{ width:360px; max-width:calc(100vw - 32px); background:#fff; border:1px solid var(--line);
    border-radius:16px; padding:32px 28px; box-shadow:0 8px 40px rgba(20,24,40,.06); }}
  .logo {{ display:flex; align-items:center; gap:8px; margin-bottom:22px; }}
  .logo .mark {{ width:28px; height:28px; border-radius:8px; background:var(--brand);
    color:#fff; font-weight:700; display:grid; place-items:center; font-size:14px; }}
  .logo b {{ font-size:15px; }}
  h1 {{ font-size:19px; margin:0 0 4px; }}
  p.sub {{ color:var(--muted); font-size:13px; margin:0 0 20px; }}
  .tabs {{ display:flex; gap:4px; margin-bottom:16px; background:var(--bg); padding:3px; border-radius:9px; }}
  .tabs button {{ flex:1; border:0; background:transparent; padding:7px; border-radius:7px;
    font-size:13px; color:var(--ink-2); cursor:pointer; }}
  .tabs button.on {{ background:#fff; color:var(--ink); box-shadow:0 1px 3px rgba(0,0,0,.06); font-weight:600; }}
  label {{ display:block; font-size:12px; color:var(--ink-2); margin:14px 0 6px; }}
  input {{ width:100%; padding:10px 12px; border:1px solid var(--line); border-radius:9px;
    font-size:14px; outline:none; transition:.15s; }}
  input:focus {{ border-color:var(--brand); }}
  .row {{ display:flex; gap:8px; }}
  .row input {{ flex:1; }}
  .row button.code {{ white-space:nowrap; border:1px solid var(--line); background:#fff;
    border-radius:9px; padding:0 12px; font-size:13px; color:var(--brand); cursor:pointer; }}
  .row button.code:disabled {{ color:var(--muted); cursor:not-allowed; }}
  button.primary {{ width:100%; margin-top:20px; padding:11px; border:0; border-radius:9px;
    background:var(--brand); color:#fff; font-size:14px; font-weight:600; cursor:pointer; transition:.15s; }}
  button.primary:hover {{ background:var(--brand-deep); }}
  button.primary:disabled {{ opacity:.6; cursor:not-allowed; }}
  button.google {{ width:100%; margin-top:10px; padding:10px; border:1px solid var(--line);
    background:#fff; border-radius:9px; font-size:14px; cursor:pointer; }}
  .msg {{ margin-top:14px; font-size:13px; min-height:18px; }}
  .msg.err {{ color:#d64545; }}
  .msg.ok {{ color:#2b8a3e; }}
  .foot {{ margin-top:18px; font-size:12px; color:var(--muted); text-align:center; }}
  .foot a {{ color:var(--brand); cursor:pointer; text-decoration:none; }}
</style>
</head>
<body>
  <div class="card">
    <div class="logo"><span class="mark">X</span><b>xsticq 账号</b></div>
    <h1 id="title">登录</h1>
    <p class="sub">一个账号，畅行所有 xsticq 应用</p>

    <div class="tabs">
      <button id="tabPwd" class="on" onclick="switchTab('pwd')">密码登录</button>
      <button id="tabOtp" onclick="switchTab('otp')">验证码登录</button>
    </div>

    <form id="form" onsubmit="return submitForm(event)">
      <div id="nameField" style="display:none">
        <label>昵称（可选）</label>
        <input id="name" autocomplete="name"/>
      </div>
      <label>邮箱</label>
      <input id="email" type="email" autocomplete="email" required/>

      <div id="pwdField">
        <label>密码</label>
        <input id="password" type="password" autocomplete="current-password"/>
      </div>

      <div id="otpField" style="display:none">
        <label>验证码</label>
        <div class="row">
          <input id="code" inputmode="numeric" autocomplete="one-time-code"/>
          <button type="button" class="code" id="sendBtn" onclick="sendCode()">获取验证码</button>
        </div>
      </div>

      <button type="submit" class="primary" id="submitBtn">登录</button>
      {google_html}
    </form>

    <div class="msg" id="msg"></div>
    <div class="foot" id="foot">
      还没有账号？<a onclick="switchMode('register')">注册</a>
    </div>
  </div>

<script>
const REDIRECT = {redirect_js};
let tab = 'pwd';       // pwd | otp
let mode = 'login';    // login | register
const $ = (id) => document.getElementById(id);

function switchTab(t) {{
  tab = t;
  $('tabPwd').classList.toggle('on', t==='pwd');
  $('tabOtp').classList.toggle('on', t==='otp');
  $('pwdField').style.display = t==='pwd' ? '' : 'none';
  $('otpField').style.display = t==='otp' ? '' : 'none';
  setMsg('');
}}

function switchMode(m) {{
  mode = m;
  const reg = m==='register';
  $('title').textContent = reg ? '注册' : '登录';
  $('nameField').style.display = reg ? '' : 'none';
  $('submitBtn').textContent = reg ? '注册并登录' : '登录';
  $('foot').innerHTML = reg
    ? '已有账号？<a onclick="switchMode(\\'login\\')">去登录</a>'
    : '还没有账号？<a onclick="switchMode(\\'register\\')">注册</a>';
  if (reg) switchTab('pwd');
  setMsg('');
}}

function setMsg(text, kind) {{
  const el = $('msg');
  el.textContent = text || '';
  el.className = 'msg' + (kind ? ' ' + kind : '');
}}

async function api(path, body) {{
  const res = await fetch('/api/auth' + path, {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    credentials:'include', body: JSON.stringify(body),
  }});
  const data = await res.json().catch(() => ({{}}));
  if (!res.ok) throw new Error(data.detail || '请求失败');
  return data;
}}

let cooldown = 0;
async function sendCode() {{
  const email = $('email').value.trim();
  if (!email) return setMsg('请先填邮箱', 'err');
  try {{
    const r = await api('/email/send-code', {{ email }});
    setMsg('验证码已发送，请查收', 'ok');
    cooldown = r.resend_after || 60;
    const btn = $('sendBtn');
    const tick = () => {{
      btn.disabled = cooldown > 0;
      btn.textContent = cooldown > 0 ? cooldown + 's' : '获取验证码';
      if (cooldown-- > 0) setTimeout(tick, 1000);
    }};
    tick();
  }} catch (e) {{ setMsg(e.message, 'err'); }}
}}

async function submitForm(ev) {{
  ev.preventDefault();
  const email = $('email').value.trim();
  const btn = $('submitBtn');
  btn.disabled = true;
  try {{
    if (mode === 'register') {{
      await api('/register', {{ email, password: $('password').value, name: $('name').value.trim() }});
    }} else if (tab === 'pwd') {{
      await api('/login', {{ email, password: $('password').value }});
    }} else {{
      await api('/email/verify', {{ email, code: $('code').value.trim() }});
    }}
    setMsg('成功，正在跳转…', 'ok');
    window.location.href = REDIRECT;
  }} catch (e) {{
    setMsg(e.message, 'err');
    btn.disabled = false;
  }}
  return false;
}}

const gb = document.getElementById('googleBtn');
if (gb) gb.onclick = () => {{
  window.location.href = '/api/auth/google/login?redirect=' + encodeURIComponent(REDIRECT);
}};
</script>
</body>
</html>"""
