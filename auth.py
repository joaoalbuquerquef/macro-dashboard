"""
Autenticação, papéis, proteção CSRF e limite de chamadas.

Variáveis de ambiente:
  APP_USERS     usuários individuais, um por linha ou separados por ";", no formato
                usuario:papel:hash   (papel = admin ou viewer)
                Gere cada linha com: python manage_users.py <usuario> <papel>
  APP_PASSWORD  modo legado: senha única compartilhada (vale como admin).
                Ignorada quando APP_USERS está definida.
  SECRET_KEY    chave para assinar o cookie de sessão (obrigatória quando há login ou no Railway).
                Gere com: python -c "import secrets; print(secrets.token_hex(32))"

  LOGIN_RATE_LIMIT       padrão "5 per minute;30 per hour" (por IP)
  COMMENTARY_RATE_LIMIT  padrão "10 per hour" (por usuário; respostas em cache não contam)
  REFRESH_RATE_LIMIT     padrão "6 per hour" (por usuário)

Rodando localmente sem APP_USERS nem APP_PASSWORD, o login fica desativado (acesso como admin).
No Railway (RAILWAY_ENVIRONMENT definido), sem nenhum dos dois o app bloqueia o acesso.
"""

import hmac
import logging
import os
import secrets
from datetime import timedelta
from functools import wraps

from flask import jsonify, redirect, render_template_string, request, session, url_for
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFError, CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

logger = logging.getLogger("macro_dashboard.auth")

ROLES = ("admin", "viewer")

# Rotas liberadas sem login (o health check do Railway não tem sessão).
_PUBLIC_ENDPOINTS = ("login", "static", "health")

# Hash fixo usado quando o usuário não existe, para o tempo de resposta não revelar quem existe.
_DUMMY_HASH = generate_password_hash(secrets.token_hex(16))

LOGIN_RATE_LIMIT      = os.getenv("LOGIN_RATE_LIMIT", "5 per minute;30 per hour")
COMMENTARY_RATE_LIMIT = os.getenv("COMMENTARY_RATE_LIMIT", "10 per hour")
REFRESH_RATE_LIMIT    = os.getenv("REFRESH_RATE_LIMIT", "6 per hour")


def _rate_key() -> str:
    """Usuário logado conta por usuário; anônimo conta por IP."""
    user = session.get("user")
    return f"user:{user}" if user else f"ip:{get_remote_address()}"


# Armazenamento em memória: suficiente com um único worker do gunicorn (ver Procfile).
limiter = Limiter(key_func=_rate_key, storage_uri="memory://", default_limits=[])
csrf = CSRFProtect()


def parse_users(raw: str) -> dict:
    """Lê APP_USERS ('usuario:papel:hash' por linha ou separados por ';')."""
    users = {}
    for entry in raw.replace(";", "\n").splitlines():
        entry = entry.strip()
        if not entry:
            continue
        parts = entry.split(":", 2)
        if len(parts) != 3 or not all(parts):
            raise RuntimeError(f"Entrada inválida em APP_USERS: {entry.split(':', 1)[0]!r} (use usuario:papel:hash)")
        username, role, pw_hash = parts
        if role not in ROLES:
            raise RuntimeError(f"Papel inválido para {username!r} em APP_USERS: {role!r} (use admin ou viewer)")
        users[username.strip().lower()] = {"role": role, "hash": pw_hash}
    return users


def current_user() -> str | None:
    return session.get("user")


def current_role() -> str | None:
    return session.get("role")


def admin_required(view):
    """Restringe a rota ao papel admin."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_role() != "admin":
            logger.warning("Acesso negado a %s para %s (papel %s)", request.path, current_user(), current_role())
            return jsonify({"error": "Apenas administradores podem fazer isso."}), 403
        return view(*args, **kwargs)
    return wrapper


_LOGIN_HTML = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Acesso — {{ app_name }}</title>
  <style>
    *{box-sizing:border-box;margin:0;padding:0}
    body{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:#0f172a;
         min-height:100vh;display:flex;align-items:center;justify-content:center;padding:16px}
    .card{background:#fff;border-radius:12px;padding:32px 28px;width:100%;max-width:360px;
          box-shadow:0 10px 30px rgba(0,0,0,.35)}
    h1{font-size:1.15rem;color:#0f172a;margin-bottom:4px}
    p{font-size:.85rem;color:#64748b;margin-bottom:20px}
    label{display:block;font-size:.75rem;font-weight:600;color:#475569;margin-bottom:6px}
    label + input + label{margin-top:12px}
    input{width:100%;padding:10px 12px;border:1px solid #cbd5e1;border-radius:8px;font-size:.95rem}
    input:focus{outline:none;border-color:#2563eb;box-shadow:0 0 0 3px rgba(37,99,235,.2)}
    button{margin-top:16px;width:100%;padding:10px;border:0;border-radius:8px;background:#2563eb;
           color:#fff;font-weight:600;font-size:.95rem;cursor:pointer}
    button:hover{background:#1d4ed8}
    .err{margin-top:12px;font-size:.8rem;color:#b91c1c}
  </style>
</head>
<body>
  <form class="card" method="post">
    <h1>{{ app_name }}</h1>
    <p>Acesso restrito. {% if multi_user %}Entre com seu usuário e senha.{% else %}Digite a senha para continuar.{% endif %}</p>
    {% if multi_user %}
    <label for="usuario">Usuário</label>
    <input id="usuario" name="usuario" type="text" autofocus autocomplete="username" autocapitalize="none" required />
    {% endif %}
    <label for="senha">Senha</label>
    <input id="senha" name="senha" type="password" {% if not multi_user %}autofocus{% endif %} autocomplete="current-password" required />
    <input type="hidden" name="next" value="{{ next_url }}" />
    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}" />
    <button type="submit">Entrar</button>
    {% if erro %}<div class="err">{{ erro }}</div>{% endif %}
  </form>
</body>
</html>"""


def init_auth(app, app_name: str) -> None:
    on_railway = bool(os.getenv("RAILWAY_ENVIRONMENT"))
    users = parse_users(os.getenv("APP_USERS", ""))
    password = "" if users else os.getenv("APP_PASSWORD", "")
    multi_user = bool(users)
    login_enabled = bool(users or password)

    if users:
        logger.info("Login individual ativo: %d usuário(s), %d admin(s)",
                    len(users), sum(u["role"] == "admin" for u in users.values()))
    elif password:
        logger.warning("Modo legado: senha única compartilhada (APP_PASSWORD). Prefira APP_USERS.")

    secret_key = os.getenv("SECRET_KEY", "")
    if not secret_key:
        if on_railway or login_enabled:
            # Sem chave fixa, cada reinício gera uma nova e derruba todas as sessões.
            raise RuntimeError(
                "SECRET_KEY não configurada. Defina uma string longa e aleatória "
                "(python -c \"import secrets; print(secrets.token_hex(32))\") e reinicie."
            )
        logger.warning("SECRET_KEY ausente: usando chave temporária (só para uso local sem senha).")
        secret_key = secrets.token_hex(32)
    app.secret_key = secret_key
    app.config.update(
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=on_railway,
        # O token CSRF vale enquanto durar a sessão (12 h), não só 1 hora.
        WTF_CSRF_TIME_LIMIT=None,
    )

    # No Railway o app fica atrás de um proxy: sem isto, todo mundo teria o IP do proxy
    # e o limite de login valeria para todos ao mesmo tempo.
    if on_railway or os.getenv("TRUST_PROXY") == "1":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    csrf.init_app(app)
    limiter.init_app(app)

    @app.context_processor
    def _inject_user():
        return {"current_user": current_user(), "current_role": current_role(),
                "login_enabled": login_enabled}

    def _check_credentials(username: str, senha: str) -> str | None:
        """Devolve o papel se as credenciais conferem; senão None."""
        if users:
            user = users.get(username.strip().lower())
            ok = check_password_hash(user["hash"] if user else _DUMMY_HASH, senha)
            return user["role"] if (user and ok) else None
        if password and hmac.compare_digest(senha.encode(), password.encode()):
            return "admin"
        return None

    @app.route("/login", methods=["GET", "POST"])
    @limiter.limit(LOGIN_RATE_LIMIT, key_func=get_remote_address, methods=["POST"])
    def login():
        next_url = request.values.get("next") or "/"
        if not next_url.startswith("/") or next_url.startswith("//"):
            next_url = "/"
        erro = None
        if request.method == "POST":
            username = request.form.get("usuario", "") if multi_user else "admin"
            role = _check_credentials(username, request.form.get("senha", ""))
            if role:
                session.clear()
                session.permanent = True
                session["user"] = username.strip().lower()
                session["role"] = role
                logger.info("Login de %s (%s)", session["user"], role)
                return redirect(next_url)
            logger.warning("Tentativa de login falhou (usuário %r, IP %s)",
                           username if multi_user else "-", get_remote_address())
            erro = "Usuário ou senha incorretos." if multi_user else "Senha incorreta."
        return render_template_string(_LOGIN_HTML, app_name=app_name, next_url=next_url,
                                      erro=erro, multi_user=multi_user)

    @app.route("/logout", methods=["POST"])
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.before_request
    def _exigir_login():
        if request.endpoint in _PUBLIC_ENDPOINTS:
            return None
        if not login_enabled:
            if on_railway:
                return ("Nenhum usuário configurado no Railway. Defina APP_USERS e reinicie o serviço.", 503)
            # Uso local sem senha: entra como admin.
            session.setdefault("user", "local")
            session.setdefault("role", "admin")
            return None
        if session.get("user") and session.get("role") in ROLES:
            # Usuário removido de APP_USERS perde o acesso no próximo request.
            if users and session["user"] not in users:
                session.clear()
            else:
                if users:
                    session["role"] = users[session["user"]]["role"]
                return None
        if request.path.startswith("/api/"):
            return jsonify({"error": "Sessão expirada. Recarregue a página e entre de novo."}), 401
        return redirect(url_for("login", next=request.full_path.rstrip("?")))

    @app.errorhandler(CSRFError)
    def _csrf_error(exc):
        logger.warning("CSRF rejeitado em %s: %s", request.path, exc.description)
        msg = "Sessão expirada ou formulário inválido. Recarregue a página e tente de novo."
        if request.path.startswith("/api/"):
            return jsonify({"error": msg}), 400
        return render_template_string(_LOGIN_HTML, app_name=app_name, next_url="/",
                                      erro=msg, multi_user=multi_user), 400

    @app.errorhandler(429)
    def _rate_limited(exc):
        logger.warning("Limite de chamadas atingido em %s (%s)", request.path, _rate_key())
        if request.path.startswith("/api/"):
            return jsonify({"error": "Muitas solicitações em pouco tempo. Aguarde e tente de novo."}), 429
        return render_template_string(_LOGIN_HTML, app_name=app_name, next_url="/",
                                      erro="Muitas tentativas. Aguarde alguns minutos.",
                                      multi_user=multi_user), 429
