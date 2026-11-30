import sys
import asyncio
import html
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import streamlit as st
import requests
import pandas as pd

API_URL = "http://127.0.0.1:8000"
TIMEOUT = 5
CHAVE_TABELA = "tabela_pecas_estoque"
CENTAVOS = Decimal("0.01")
VALOR_UNITARIO_MAXIMO = Decimal("99999999.99")
# O valor-padrão inicializa o estado local; o prazo efetivo vem do backend.
SESSION_IDLE_SECONDS = 30 * 60

CAMPOS_PECA = {
    "id",
    "nome_peca",
    "codigo_fabricante",
    "valor_unitario",
    "qtd_estoque",
    "valor_total",
}

st.set_page_config(
    page_title="Controle de Estoque — Peças Automotivas",
    page_icon="🔧",
    layout="wide",
)

st.markdown("""
<style>
.stApp { background: #f3f5f8; color: #172435; }
.block-container { padding-top: 2.4rem; padding-bottom: 2rem; max-width: 1400px; }
h1 { color: #10243a; font-size: 1.9rem !important; font-weight: 750 !important; margin: 0 !important; }
h2, h3, h4 { color: #172d44; margin-top: 0.5rem !important; }
div[data-testid="stVerticalBlock"] { gap: 0.85rem; }

section[data-testid="stSidebar"] { background: #14283d; border-right: 1px solid #263d54; color: #edf3fa; }
section[data-testid="stSidebar"] * { color: #edf3fa; }
section[data-testid="stSidebar"] div[data-testid="stVerticalBlock"] { gap: 0.9rem; }
.sb-brand { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.sb-brand .nome { font-size: 1.05rem; font-weight: 750; color: #fff; }
.pill { display: inline-flex; align-items: center; gap: 6px; font-size: 0.72rem;
        padding: 4px 9px; border-radius: 999px; white-space: nowrap; }
.pill .dot { width: 7px; height: 7px; border-radius: 50%; }
.pill.on { background: #173f3c; color: #9af0c5; } .pill.on .dot { background: #49d899; }
.pill.off { background: #512e2c; color: #ffb5a8; } .pill.off .dot { background: #ff795f; }
.sb-user { display: flex; align-items: center; gap: 12px; padding: 12px;
           background: #1d344b; border: 1px solid #2c435a; border-radius: 12px; }
.sb-user .avatar { width: 40px; height: 40px; flex: 0 0 40px; border-radius: 12px;
                   background: #f28a36; color: #15283b; display: flex; align-items: center;
                   justify-content: center; font-weight: 800; font-size: 0.9rem; }
.sb-user .nome { font-size: 0.95rem; font-weight: 650; line-height: 1.2; color: #fff; }
.sb-user .perfil { font-size: 0.78rem; color: #a9bacb; }
.sb-label { font-size: 0.7rem; font-weight: 700; letter-spacing: .08em;
            text-transform: uppercase; color: #a9bacb; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chips span { font: 0.68rem/1 "IBM Plex Mono", ui-monospace, monospace; padding: 6px 7px;
              border-radius: 7px; background: #203a52; color: #dce8f4; border: 1px solid #34516b; }
section[data-testid="stSidebar"] div[data-testid="stMetric"] { background: #1d344b;
              border: 1px solid #34516b; border-radius: 12px; padding: 12px 14px; }
section[data-testid="stSidebar"] div[data-testid="stMetricLabel"] { color: #b7c8d8; }
section[data-testid="stSidebar"] div[data-testid="stMetricValue"] { color: #fff; font-size: 1.8rem; }
section[data-testid="stSidebar"] button { border-color: #47627b; }
section[data-testid="stSidebar"] button:hover { border-color: #f28a36; color: #ffc184; }

div[data-testid="stMetric"] { background: #fff; border: 1px solid #dce3eb;
    border-left: 4px solid #f28a36; border-radius: 12px; padding: 14px 18px; }
div[data-testid="stMetricLabel"] { color: #586b7f; font-weight: 600; }
div[data-testid="stMetricValue"] { color: #14283d; font-variant-numeric: tabular-nums; }
div[data-testid="stTabs"] button[role="tab"] { color: #526579; font-size: 0.95rem; font-weight: 650; }
div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] { color: #c45c12; }
div[data-testid="stForm"] { border: 0; padding: 0; }
div[data-testid="stVerticalBlockBorderWrapper"] { border: 1px solid #dce3eb; border-radius: 14px;
    background: #fff; box-shadow: 0 5px 18px rgba(20, 40, 61, 0.05); }
div.stButton > button[kind="primary"], div[data-testid="stFormSubmitButton"] button[kind="primary"] {
    background: #e97824; border-color: #e97824; color: #fff; font-weight: 700; }
div.stButton > button[kind="primary"]:hover, div[data-testid="stFormSubmitButton"] button[kind="primary"]:hover {
    background: #c96116; border-color: #c96116; color: #fff; }
.id-peca { color: #728397; font-size: 0.82rem; font-weight: 450; margin-left: 8px; }
.vazio { border: 1px dashed #aab8c7; background: #fff; border-radius: 12px;
         padding: 20px; text-align: center; color: #607387; }
.aviso-api { background: #fff2e8; color: #8e4310; border: 1px solid #f2c49f;
             border-radius: 10px; padding: 12px 16px; font-size: 0.9rem; }
.login-header .icone { font-size: 2.2rem; }
</style>
""", unsafe_allow_html=True)


def headers_jwt():
    token = st.session_state.get("token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def api_online():
    """Faz um health check rápido, sem depender de uma chamada protegida."""
    try:
        response = requests.get(API_URL, timeout=2)

        return response.status_code == 200
    except requests.exceptions.RequestException:
        return False


def possui_scope(scope):
    usuario = st.session_state.get("usuario") or {}

    return scope in usuario.get("scopes", [])


def limpar_edicao():
    st.session_state.id_carregado_formulario = None

    for chave in ("edit_nome_peca", "edit_codigo_fabricante", "edit_valor_unitario", "edit_qtd_estoque"):
        st.session_state.pop(chave, None)


def limpar_selecao():
    st.session_state.id_selecionado = None
    limpar_edicao()


def agendar_limpeza_edicao():
    """Limpa widgets no início do próximo rerun, antes de recriá-los."""
    st.session_state.id_selecionado = None
    st.session_state.limpar_edicao_pendente = True


def limpar_sessao():
    st.session_state.token = None
    st.session_state.refresh_token = None
    st.session_state.usuario = None
    st.session_state.sessao_id = None
    st.session_state.id_selecionado = None
    st.session_state.access_expira_em = None
    st.session_state.refresh_expira_em = None
    st.session_state.horario_expiracao = None
    st.session_state.session_idle_seconds = SESSION_IDLE_SECONDS
    st.session_state.id_carregado_formulario = None
    st.session_state.limpar_edicao_pendente = True


def registrar_atividade():
    if not st.session_state.get("token"):
        return

    st.session_state.horario_expiracao = (
        datetime.now(timezone.utc) + timedelta(seconds=st.session_state.session_idle_seconds)
    )


def salvar_tokens(dados):
    agora = datetime.now(timezone.utc)
    access_seconds = int(dados["expires_in"])
    refresh_seconds = int(dados["refresh_expires_in"])
    idle_seconds = int(dados["session_idle_seconds"])

    st.session_state.token = dados["access_token"]
    st.session_state.refresh_token = dados["refresh_token"]
    st.session_state.usuario = dados["usuario"]
    st.session_state.sessao_id = dados["usuario"]["sessao_id"]
    st.session_state.access_expira_em = agora + timedelta(seconds=access_seconds)
    st.session_state.refresh_expira_em = agora + timedelta(seconds=refresh_seconds)
    st.session_state.session_idle_seconds = idle_seconds
    registrar_atividade()


def resposta_token_valida(dados):
    if not isinstance(dados, dict):
        return False

    usuario = dados.get("usuario")

    return (
        isinstance(dados.get("access_token"), str)
        and bool(dados["access_token"])
        and isinstance(dados.get("refresh_token"), str)
        and bool(dados["refresh_token"])
        and str(dados.get("token_type", "")).lower() == "bearer"
        and type(dados.get("expires_in")) is int
        and dados["expires_in"] > 0
        and type(dados.get("refresh_expires_in")) is int
        and dados["refresh_expires_in"] > 0
        and type(dados.get("session_idle_seconds")) is int
        and dados["session_idle_seconds"] > 0
        and isinstance(usuario, dict)
        and {"id", "username", "role", "scopes", "sessao_id"}.issubset(usuario)
        and type(usuario.get("id")) is int
        and isinstance(usuario.get("username"), str)
        and isinstance(usuario.get("role"), str)
        and isinstance(usuario.get("scopes"), list)
        and all(isinstance(scope, str) for scope in usuario["scopes"])
        and isinstance(usuario.get("sessao_id"), str)
        and bool(usuario["sessao_id"])
    )


def logout_backend():
    refresh_token = st.session_state.get("refresh_token")
    if not refresh_token:
        return

    try:
        requests.post(f"{API_URL}/logout", json={"refresh_token": refresh_token}, timeout=TIMEOUT)
    except requests.exceptions.RequestException:
        pass


def logout():
    try:
        logout_backend()
    finally:
        limpar_sessao()


def renovar_token():
    refresh_token = st.session_state.get("refresh_token")
    if not refresh_token:
        return None

    try:
        response = requests.post(f"{API_URL}/refresh", json={"refresh_token": refresh_token}, timeout=TIMEOUT)
    except requests.exceptions.RequestException:
        return None

    if response.status_code == 200:
        try:
            dados = response.json()
        except (ValueError, requests.exceptions.JSONDecodeError):
            return response

        if resposta_token_valida(dados):
            salvar_tokens(dados)

    # Devolve o objeto HTTP para preservar o status e o detalhe da falha.
    return response


def detalhe_resposta(response):
    try:
        corpo = response.json()
        if isinstance(corpo, dict):
            return corpo.get("detail", corpo)

        return corpo
    except (ValueError, requests.exceptions.JSONDecodeError):
        return response.text or "A API não retornou detalhes do erro."


def mostrar_erro_api(response):
    detalhe = detalhe_resposta(response)

    if response.status_code == 401:
        st.error(f"🔒 {detalhe}")
    elif response.status_code == 403:
        st.error(f"⛔ {detalhe}")
    else:
        st.error(f"Erro {response.status_code}: {detalhe}")


def requisitar_api(metodo, caminho, *, autenticada=False, verificar_status=True, **kwargs):
    cabecalhos_base = dict(kwargs.pop("headers", {}) or {})

    def enviar():
        cabecalhos = dict(cabecalhos_base)
        if autenticada:
            cabecalhos.update(headers_jwt())

        return requests.request(
            metodo,
            f"{API_URL}{caminho}",
            headers=cabecalhos,
            timeout=TIMEOUT,
            **kwargs,
        )

    try:
        response = enviar()

        if autenticada and response.status_code == 401:
            token_anterior = st.session_state.get("token")
            resposta_refresh = renovar_token()

            renovou = (
                resposta_refresh is not None
                and resposta_refresh.status_code == 200
                and st.session_state.get("token") != token_anterior
            )

            if renovou:
                response = enviar()

            if not renovou or response.status_code == 401:
                if renovou and response.status_code == 401:
                    detalhe = detalhe_resposta(response)
                elif resposta_refresh is None:
                    detalhe = "Não foi possível obter resposta do endpoint /refresh."
                elif not renovou and resposta_refresh.status_code == 200:
                    detalhe = (
                        "O endpoint /refresh respondeu 200, mas o payload de tokens "
                        "estava inválido ou incompleto."
                    )
                else:
                    detalhe = detalhe_resposta(resposta_refresh)

                logout_backend()
                limpar_sessao()
                st.error(
                    "🔒 Sua sessão expirou, o refresh token foi invalidado ou "
                    "a conta não está mais disponível. "
                    f"Detalhe da API: {detalhe}. Você será desconectado."
                )
                time.sleep(2)
                st.rerun()
    except requests.exceptions.ConnectionError:
        st.error("Não foi possível conectar à API.")
        return None
    except requests.exceptions.Timeout:
        st.error("A API demorou muito para responder.")
        return None
    except requests.exceptions.RequestException as erro:
        st.error(f"Erro de comunicação com a API: {erro}")
        return None

    if verificar_status and not response.ok:
        mostrar_erro_api(response)

    return response


def validar_resposta_json(
    response,
    status_esperado=200,
    *,
    contexto="a resposta da API",
    campos_obrigatorios=(),
    tipo_esperado=dict,
):
    """Valida status, JSON e estrutura mínima esperada pela chamada."""
    if response is None:
        return None

    if response.status_code != status_esperado:
        mostrar_erro_api(response)

        return None

    try:
        dados = response.json()
    except (ValueError, requests.exceptions.JSONDecodeError):
        st.error(f"A API retornou JSON inválido para {contexto}.")
        return None
    if tipo_esperado is not None and not isinstance(dados, tipo_esperado):
        st.error(f"A API retornou um formato inesperado para {contexto}.")
        return None
    if isinstance(dados, dict):
        ausentes = [campo for campo in campos_obrigatorios if campo not in dados]
        if ausentes:
            st.error(f"A resposta de {contexto} está incompleta; faltam: {', '.join(ausentes)}.")
            return None

    return dados


def valor_decimal(valor):
    try:
        resultado = Decimal(str(valor)).quantize(
            CENTAVOS,
            rounding=ROUND_HALF_UP,
        )

        return resultado if resultado.is_finite() else None
    except (InvalidOperation, TypeError, ValueError):
        return None


def formatar_moeda(moeda, valor):
    return f"{moeda} {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def formatar_tempo(segundos):
    segundos = max(0, int(segundos))
    horas, resto = divmod(segundos, 3600)
    minutos, segundos = divmod(resto, 60)
    return f"{horas:02d}:{minutos:02d}:{segundos:02d}" if horas else f"{minutos:02d}:{segundos:02d}"


def validar_peca_formulario(nome_peca, codigo_fabricante, valor_unitario):
    """Validação local; a API repete as regras e é a fonte de verdade."""
    nome_normalizado = nome_peca.strip()
    codigo_normalizado = codigo_fabricante.strip()

    if not nome_normalizado:
        return "Informe o nome da peça."
    if len(nome_normalizado) > 200:
        return "O nome da peça deve ter no máximo 200 caracteres."
    if not codigo_normalizado:
        return "Informe o código do fabricante."
    if len(codigo_normalizado) > 80:
        return "O código do fabricante deve ter no máximo 80 caracteres."
    if valor_unitario is None or valor_unitario <= 0:
        return "Informe um valor unitário válido maior que zero."
    if valor_unitario > VALOR_UNITARIO_MAXIMO:
        return "O valor unitário deve ser no máximo R$ 99.999.999,99."
    return None


@st.fragment(run_every="10s")
def painel_expiracao():
    if not st.session_state.get("token"):
        return

    agora = datetime.now(timezone.utc)
    horario_expiracao = st.session_state.get("horario_expiracao")
    if horario_expiracao is None:
        return

    restante_inatividade = (horario_expiracao - agora).total_seconds()
    access_expira_em = st.session_state.get("access_expira_em")
    refresh_expira_em = st.session_state.get("refresh_expira_em")
    restante_access = (access_expira_em - agora).total_seconds() if access_expira_em else 0
    restante_refresh = (refresh_expira_em - agora).total_seconds() if refresh_expira_em else 0

    st.metric("Sessão expira por inatividade em", formatar_tempo(restante_inatividade))

    if restante_access > 0:
        st.caption(
            f"🔑 Access token expira em {formatar_tempo(restante_access)} — "
            "renovação automática na próxima chamada protegida."
        )
    else:
        st.caption("⌛ Access token expirado. Será renovado na próxima chamada protegida.")

    st.caption(f"🔄 Refresh token: {max(0, restante_refresh / 86400):.1f} dias restantes.")

    if 0 < restante_inatividade <= 300:
        st.warning("A sessão será encerrada em menos de 5 minutos.")

    if restante_inatividade <= 0:
        st.error("⛔ Sessão encerrada por inatividade. Redirecionando...")
        time.sleep(2)
        logout()
        st.rerun()


def fechar_edicao():
    agendar_limpeza_edicao()
    st.session_state.geracao_tabela += 1


@st.dialog("Cadastrar Nova Peça")
def dialogo_nova_peca():
    with st.form("form_cadastro", clear_on_submit=True):
        nome_peca = st.text_input("Nome da peça")
        codigo_fabricante = st.text_input("Código do fabricante")

        c1, c2 = st.columns(2)
        with c1:
            valor_unitario = st.number_input(
                "Valor unitário (R$)", min_value=0.01, value=1.00,
                max_value=float(VALOR_UNITARIO_MAXIMO), step=1.0, format="%.2f",
            )
        with c2:
            qtd_estoque = st.number_input("Quantidade em estoque", min_value=0, value=1, step=1)

        cadastrar = st.form_submit_button("Cadastrar Nova Peça", type="primary", width="stretch")

    if cadastrar:
        registrar_atividade()
        valor_decimal_unitario = valor_decimal(valor_unitario)
        erro = validar_peca_formulario(nome_peca, codigo_fabricante, valor_decimal_unitario)

        if erro:
            st.error(erro)
        else:
            payload = {
                "nome_peca": nome_peca.strip(),
                "codigo_fabricante": codigo_fabricante.strip(),
                "valor_unitario": format(valor_decimal_unitario, ".2f"),
                "qtd_estoque": int(qtd_estoque),
            }

            response = requisitar_api(
                "POST", "/pecas", autenticada=True,
                verificar_status=False, json=payload,
            )

            resultado = validar_resposta_json(
                response,
                status_esperado=201,
                contexto="a confirmação do cadastro da peça",
                campos_obrigatorios=("mensagem", "peca"),
            )

            if resultado is not None:
                peca_resultado = resultado["peca"]
                if not isinstance(peca_resultado, dict) or not CAMPOS_PECA.issubset(peca_resultado):
                    st.error("A API confirmou o cadastro, mas retornou os dados da peça incompletos.")
                else:
                    st.success(resultado["mensagem"])
                    st.session_state.geracao_tabela += 1
                    agendar_limpeza_edicao()
                    time.sleep(1)
                    st.rerun()


# Inicialização do estado e limpeza segura de widgets antes de renderizá-los.
for chave, valor_inicial in (
    ("token", None),
    ("refresh_token", None),
    ("usuario", None),
    ("sessao_id", None),
    ("id_selecionado", None),
    ("id_carregado_formulario", None),
    ("limpar_edicao_pendente", False),
    ("geracao_tabela", 0),
    ("chave_tabela_anterior", None),
    ("access_expira_em", None),
    ("refresh_expira_em", None),
    ("horario_expiracao", None),
    ("session_idle_seconds", SESSION_IDLE_SECONDS),
):
    if chave not in st.session_state:
        st.session_state[chave] = valor_inicial

if st.session_state.limpar_edicao_pendente:
    limpar_edicao()
    st.session_state.limpar_edicao_pendente = False

# Health check curto para dar ao operador um sinal visível sobre a API.
API_ONLINE = api_online()

# LOGIN / CADASTRO
if not st.session_state.token:
    # Estilo exclusivo da tela de login: cartão centralizado, sem barra lateral.
    st.markdown("""
    <style>
    section[data-testid="stSidebar"], div[data-testid="stSidebarCollapsedControl"] { display: none; }
    .stApp { background: #eef2f6; }
    .block-container { max-width: 440px; padding-top: 5rem; }
    .login-header { margin-bottom: 0.4rem; }
    .login-header .icone { font-size: 2rem; line-height: 1; }
    .login-header h1 { font-size: 1.6rem !important; margin: 0.5rem 0 0.2rem 0 !important; }
    .login-header p { color: #607387; margin: 0; font-size: 0.9rem; }
    div[data-testid="stForm"] { background: #fff; border: 1px solid #dce3eb; border-radius: 14px;
        padding: 1.4rem; box-shadow: 0 8px 26px rgba(20, 40, 61, 0.08); }
    div[data-testid="stTabs"] button[role="tab"] { font-weight: 600; }
    .login-rodape { font-size: 0.78rem; color: #607387; text-align: center;
        border-top: 1px solid #dce3eb; padding-top: 0.9rem; margin-top: 0.6rem; }
    .login-rodape .on { color: #19764c; } .login-rodape .off { color: #a23d32; }
    </style>
    <div class="login-header">
        <div class="icone">🔧</div>
        <h1>Controle de Estoque</h1>
        <p>Acesse para gerenciar peças automotivas.</p>
    </div>
    """, unsafe_allow_html=True)

    col_login, col_cadastro = st.tabs(["🔓 Entrar", "➕ Criar usuário"])

    with col_login:
        with st.form("form_login"):
            username = st.text_input("Usuário", placeholder="Digite seu usuário")
            senha = st.text_input("Senha", type="password", placeholder="Digite sua senha")
            entrar = st.form_submit_button("Entrar", type="primary", width="stretch")

        if entrar:
            if not username.strip() or not senha:
                st.error("Informe usuário e senha.")
            else:
                response = requisitar_api(
                    "POST",
                    "/token",
                    verificar_status=False,
                    data={"username": username.strip(), "password": senha},
                )

                dados = validar_resposta_json(
                    response,
                    contexto="o login",
                    campos_obrigatorios=(
                        "access_token", "refresh_token", "token_type",
                        "expires_in", "refresh_expires_in",
                        "session_idle_seconds", "usuario",
                    ),
                )

                if dados is not None:
                    if resposta_token_valida(dados):
                        salvar_tokens(dados)
                        st.rerun()
                    else:
                        st.error("A API retornou dados de login incompletos ou inválidos.")

    with col_cadastro:
        with st.form("form_usuario"):
            novo_usuario = st.text_input("Novo usuário")
            nova_senha = st.text_input("Nova senha", type="password")
            confirmar = st.text_input("Confirmar senha", type="password")
            cadastrar_usuario = st.form_submit_button("Criar usuário", width="stretch")

        if cadastrar_usuario:
            if not novo_usuario.strip():
                st.error("Informe o nome do usuário.")
            elif not 3 <= len(novo_usuario.strip()) <= 50:
                st.error("O nome de usuário deve ter entre 3 e 50 caracteres.")
            elif nova_senha != confirmar:
                st.error("As senhas não coincidem.")
            elif len(nova_senha) < 6:
                st.error("A senha deve possuir pelo menos 6 caracteres.")
            else:
                response = requisitar_api(
                    "POST",
                    "/usuarios",
                    verificar_status=False,
                    json={"username": novo_usuario.strip(), "senha": nova_senha},
                )

                dados_cadastro = validar_resposta_json(
                    response,
                    status_esperado=201,
                    contexto="o cadastro do usuário",
                    campos_obrigatorios=("mensagem", "id", "username", "role"),
                )

                if dados_cadastro is not None:
                    st.success(dados_cadastro["mensagem"])

    estado_api = (
        '<span class="on">● API online</span>' if API_ONLINE
        else '<span class="off">● API indisponível</span>'
    )
    st.markdown(
        f'<div class="login-rodape">{estado_api} · Sessão encerra após 30 min sem atividade</div>',
        unsafe_allow_html=True,
    )
    st.stop()

# Perfil e permissões são renovados/validados pela API em cada execução do painel.
response = requisitar_api("GET", "/me", autenticada=True, verificar_status=False)
if response is None:
    st.stop()

usuario_atualizado = validar_resposta_json(
    response,
    contexto="o perfil do usuário",
    campos_obrigatorios=("id", "username", "role", "scopes", "sessao_id"),
)

if (
    not isinstance(usuario_atualizado, dict)
    or type(usuario_atualizado.get("id")) is not int
    or not isinstance(usuario_atualizado.get("username"), str)
    or not isinstance(usuario_atualizado.get("role"), str)
    or not isinstance(usuario_atualizado.get("scopes"), list)
    or not all(isinstance(scope, str) for scope in usuario_atualizado.get("scopes", []))
    or not isinstance(usuario_atualizado.get("sessao_id"), str)
    or not usuario_atualizado.get("sessao_id")
):
    st.error("A API retornou um perfil ou uma lista de permissões inválidos.")
    st.stop()

if st.session_state.get("sessao_id") != usuario_atualizado["sessao_id"]:
    st.error("A sessão retornada pela API não corresponde à sessão local. Entre novamente.")
    logout()
    st.rerun()

st.session_state.usuario = usuario_atualizado
st.session_state.sessao_id = usuario_atualizado["sessao_id"]

# A API confirmou a sessão ativa neste rerun, então o contador local acompanha
# a atividade que acabou de ser registrada no backend.
registrar_atividade()
usuario = usuario_atualizado

pill_api = (
    '<span class="pill on"><span class="dot"></span>API online</span>' if API_ONLINE
    else '<span class="pill off"><span class="dot"></span>API offline</span>'
)
nome_usuario = str(usuario.get("username", "—"))
perfil_usuario = "Administrador" if usuario.get("role") == "admin" else "Usuário comum"
chips_scopes = "".join(
    f"<span>{html.escape(str(scope))}</span>" for scope in usuario.get("scopes", [])
)

st.sidebar.markdown(
    f"""
    <div class="sb-brand"><span class="nome">🔧 Estoque Auto</span>{pill_api}</div>
    <div class="sb-user">
        <div class="avatar">{html.escape(nome_usuario[:2].upper())}</div>
        <div><div class="nome">{html.escape(nome_usuario)}</div><div class="perfil">{perfil_usuario}</div></div>
    </div>
    <div class="sb-label">Permissões</div>
    <div class="chips">{chips_scopes}</div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    painel_expiracao()

if st.sidebar.button("🚪 Sair", width="stretch"):
    logout()
    st.rerun()

if not API_ONLINE:
    st.markdown(
        '<div class="aviso-api">☁️ API indisponível em 127.0.0.1:8000. '
        "As ações ficam bloqueadas até a reconexão.</div>",
        unsafe_allow_html=True,
    )

col_cabecalho, col_novo = st.columns([4, 1.4], vertical_alignment="center")
col_cabecalho.title("Painel de Controle de Estoque — Peças Automotivas")
if possui_scope("pecas:create"):
    if col_novo.button("➕ Cadastrar Nova Peça", type="primary", width="stretch"):
        registrar_atividade()
        dialogo_nova_peca()

# Métricas do estoque
response_valor = requisitar_api(
    "GET", "/pecas/valor-estoque", autenticada=True, verificar_status=False
)

if response_valor is None:
    st.stop()

valor_estoque = validar_resposta_json(
    response_valor,
    contexto="o valor total em estoque",
    campos_obrigatorios=("valor_total", "moeda"),
)

if valor_estoque is None:
    st.stop()

total_estoque_reais = valor_decimal(valor_estoque["valor_total"])
if total_estoque_reais is None:
    st.error("A API retornou o valor total em estoque em formato inválido.")
    st.stop()

response_quantidade = requisitar_api(
    "GET", "/pecas/quantidade", autenticada=True, verificar_status=False
)

if response_quantidade is None:
    st.stop()

quantidade_json = validar_resposta_json(
    response_quantidade,
    contexto="as quantidades de peças em estoque",
    campos_obrigatorios=("quantidade_pecas", "quantidade_total"),
)

if quantidade_json is None:
    st.stop()

try:
    total_itens_cadastrados = int(quantidade_json["quantidade_pecas"])
    quantidade_total_pecas = int(quantidade_json["quantidade_total"])
except (TypeError, ValueError):
    st.error("A API retornou quantidades de peças em formato inválido.")
    st.stop()

metricas = st.columns(3)
metricas[0].metric("Total de Itens Cadastrados", total_itens_cadastrados, border=True)
metricas[1].metric("Quantidade Total de Peças", quantidade_total_pecas, border=True)
metricas[2].metric(
    "Valor Total em Estoque (R$)",
    formatar_moeda(valor_estoque["moeda"], total_estoque_reais),
    border=True,
)

if possui_scope("auditoria:read"):
    aba_pecas, aba_auditoria = st.tabs(["🔩 Peças em Estoque", "📋 Logs de Auditoria"])
else:
    (aba_pecas,) = st.tabs(["🔩 Peças em Estoque"])
    aba_auditoria = None

with aba_pecas:
    st.subheader("Peças em Estoque")
    col_texto, col_estoque = st.columns([3, 1])
    with col_texto:
        busca_texto = st.text_input(
            "Filtrar por nome ou código do fabricante",
            label_visibility="collapsed",
            placeholder="🔎 Nome da peça ou código do fabricante",
            on_change=registrar_atividade,
        )
    with col_estoque:
        busca_estoque = st.number_input(
            "Quantidade mínima em estoque",
            min_value=0,
            value=0,
            step=1,
            label_visibility="collapsed",
            help="Filtrar por quantidade mínima disponível",
            on_change=registrar_atividade,
        )

    params = {}
    if busca_texto.strip():
        params["texto"] = busca_texto.strip()
    if busca_estoque > 0:
        params["min_qtd_estoque"] = int(busca_estoque)

    response_busca = requisitar_api(
        "GET", "/pecas/busca", autenticada=True,
        verificar_status=False, params=params,
    )

    if response_busca is None:
        st.stop()

    dados_pecas = validar_resposta_json(response_busca, contexto="a lista de peças")

    if not isinstance(dados_pecas, dict):
        st.error("A API retornou uma lista de peças em formato inválido.")
        st.stop()

    total_encontrado = len(dados_pecas)
    st.caption(
        f"{total_encontrado} "
        f"{'registro encontrado' if total_encontrado == 1 else 'registros encontrados'}"
    )

    if dados_pecas:
        dados_lista = []

        try:
            for id_peca, dados in dados_pecas.items():
                if not isinstance(dados, dict):
                    raise ValueError("estrutura inválida")

                if not CAMPOS_PECA.issubset(dados):
                    raise ValueError("campos da peça ausentes")

                valor_unitario = valor_decimal(dados["valor_unitario"])
                valor_total = valor_decimal(dados["valor_total"])
                qtd_estoque = int(dados["qtd_estoque"])

                if valor_unitario is None or valor_total is None or qtd_estoque < 0:
                    raise ValueError("valor ou quantidade inválidos")

                status_estoque = "⚠️ Estoque Baixo" if qtd_estoque < 5 else "✅ Adequado"
                dados_lista.append({
                    "ID": int(dados["id"]),
                    "Peça": str(dados["nome_peca"]),
                    "Código do Fabricante": str(dados["codigo_fabricante"]),
                    "Valor Unitário (R$)": float(valor_unitario),
                    "Qtd. em Estoque": qtd_estoque,
                    "Valor Total (R$)": float(valor_total),
                    "Status": status_estoque,
                })
        except (KeyError, TypeError, ValueError, InvalidOperation):
            st.error("A API retornou dados inválidos para uma das peças.")
            st.stop()

        df = pd.DataFrame(dados_lista)
        ids_visiveis = [int(valor) for valor in df["ID"].tolist()]
        chave_ids = "_".join(map(str, ids_visiveis))
        chave_tabela_atual = f"{CHAVE_TABELA}_{chave_ids}_{st.session_state.geracao_tabela}"

        if st.session_state.chave_tabela_anterior != chave_tabela_atual:
            if st.session_state.id_selecionado not in ids_visiveis:
                limpar_selecao()
            st.session_state.chave_tabela_anterior = chave_tabela_atual

        evento = st.dataframe(
            df,
            key=chave_tabela_atual,
            width="stretch",
            height=min(40 * (len(df) + 1) + 3, 420),
            row_height=36,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-cell",
            column_config={
                "ID": st.column_config.NumberColumn("ID", width="small"),
                "Peça": st.column_config.TextColumn("Peça", width="large"),
                "Código do Fabricante": st.column_config.TextColumn("Código do Fabricante", width="medium"),
                "Valor Unitário (R$)": st.column_config.NumberColumn("Valor Unitário (R$)", format="R$ %.2f"),
                "Qtd. em Estoque": st.column_config.NumberColumn(
                    "Qtd. em Estoque", width="small", format="%d",
                ),
                "Valor Total (R$)": st.column_config.NumberColumn(
                    "Valor Total (R$)", format="R$ %.2f"
                ),
                "Status": st.column_config.TextColumn("Status", width="medium"),
            },
        )

        celulas = evento.selection.cells
        if celulas:
            indice = celulas[0][0]

            if isinstance(indice, int) and 0 <= indice < len(df):
                id_clicado = int(df.iloc[indice]["ID"])

                if st.session_state.id_selecionado != id_clicado:
                    st.session_state.id_selecionado = id_clicado
                    limpar_edicao()
                    registrar_atividade()
    else:
        st.warning("Nenhuma peça encontrada.")
        limpar_selecao()
        st.session_state.chave_tabela_anterior = None

    # Edição / exclusão
    id_selecionado = st.session_state.get("id_selecionado")
    if id_selecionado is not None:
        response_peca = requisitar_api(
            "GET", f"/pecas/{id_selecionado}",
            autenticada=True, verificar_status=False,
        )

        if response_peca is None:
            st.stop()

        if response_peca.status_code == 404:
            agendar_limpeza_edicao()
            st.session_state.aviso_peca_removida = True
            st.rerun()

        dados_atuais = validar_resposta_json(
            response_peca,
            contexto="a peça selecionada",
            campos_obrigatorios=tuple(sorted(CAMPOS_PECA)),
        )

        if dados_atuais is None:
            st.stop()

        if st.session_state.get("id_carregado_formulario") != id_selecionado:
            valor_unitario_atual = valor_decimal(dados_atuais.get("valor_unitario"))

            try:
                qtd_estoque_atual = int(dados_atuais["qtd_estoque"])
            except (TypeError, ValueError):
                qtd_estoque_atual = None

            if valor_unitario_atual is None or qtd_estoque_atual is None:
                st.error("A API retornou valores inválidos para a peça selecionada.")
                st.stop()

            st.session_state.id_carregado_formulario = id_selecionado
            st.session_state.edit_nome_peca = dados_atuais.get("nome_peca", "")
            st.session_state.edit_codigo_fabricante = dados_atuais.get("codigo_fabricante", "")
            st.session_state.edit_valor_unitario = float(valor_unitario_atual)
            st.session_state.edit_qtd_estoque = qtd_estoque_atual

        pode_excluir = possui_scope("pecas:delete")

        with st.container(border=True):
            cab_peca, cab_fechar = st.columns([5, 1], vertical_alignment="center")
            cab_peca.markdown(
                "#### Editar Peça"
                f'<span class="id-peca">ID {id_selecionado} · '
                f'{html.escape(str(dados_atuais.get("nome_peca", "")))}</span>',
                unsafe_allow_html=True,
            )
            cab_fechar.button(
                "Fechar", key="fechar_edicao", on_click=fechar_edicao, width="stretch"
            )
            with st.form("form_edicao"):
                c1, c2 = st.columns([3, 2])
                with c1:
                    novo_nome_peca = st.text_input("Nome da peça", key="edit_nome_peca")
                with c2:
                    novo_codigo_fabricante = st.text_input(
                        "Código do fabricante", key="edit_codigo_fabricante"
                    )

                colunas = [1.2, 1.2, 1, 1.15] if pode_excluir else [1.2, 1.2, 1.3]
                if pode_excluir:
                    c3, c4, c5, c6 = st.columns(colunas)
                else:
                    c3, c4, c5 = st.columns(colunas)
                with c3:
                    novo_valor_unitario = st.number_input(
                        "Valor unitário (R$)", min_value=0.01, step=1.0,
                        max_value=float(VALOR_UNITARIO_MAXIMO), format="%.2f",
                        key="edit_valor_unitario",
                    )
                with c4:
                    novo_qtd_estoque = st.number_input(
                        "Quantidade em estoque", min_value=0, step=1, key="edit_qtd_estoque"
                    )
                with c5:
                    st.write("")
                    st.write("")
                    salvar = st.form_submit_button(
                        "💾 Salvar", type="primary", width="stretch",
                        disabled=not possui_scope("pecas:update"),
                    )

                excluir = False

                if pode_excluir:
                    with c6:
                        st.write("")
                        st.write("")
                        excluir = st.form_submit_button("🗑️ Excluir", width="stretch")

        if salvar:
            registrar_atividade()
            valor_decimal_unitario = valor_decimal(novo_valor_unitario)
            erro = validar_peca_formulario(
                novo_nome_peca, novo_codigo_fabricante, valor_decimal_unitario
            )

            if erro:
                st.error(erro)
            else:
                payload = {
                    "nome_peca": novo_nome_peca.strip(),
                    "codigo_fabricante": novo_codigo_fabricante.strip(),
                    "valor_unitario": format(valor_decimal_unitario, ".2f"),
                    "qtd_estoque": int(novo_qtd_estoque),
                }

                response = requisitar_api(
                    "PUT", f"/pecas/{id_selecionado}",
                    autenticada=True, verificar_status=False, json=payload,
                )

                resultado = validar_resposta_json(
                    response,
                    contexto="a confirmação da edição",
                    campos_obrigatorios=("mensagem", "peca"),
                )

                if resultado is not None:
                    peca_resultado = resultado["peca"]
                    if not isinstance(peca_resultado, dict) or not CAMPOS_PECA.issubset(peca_resultado):
                        st.error("A API confirmou a edição, mas retornou os dados da peça incompletos.")
                    else:
                        st.success(resultado["mensagem"])
                        st.session_state.geracao_tabela += 1
                        agendar_limpeza_edicao()
                        time.sleep(1)
                        st.rerun()

        if excluir:
            registrar_atividade()
            response = requisitar_api(
                "DELETE", f"/pecas/{id_selecionado}",
                autenticada=True, verificar_status=False,
            )

            resultado = validar_resposta_json(
                response,
                contexto="a confirmação da exclusão",
                campos_obrigatorios=("mensagem",),
            )

            if resultado is not None:
                st.success(resultado["mensagem"])
                st.session_state.geracao_tabela += 1
                agendar_limpeza_edicao()
                time.sleep(3)
                st.rerun()
    else:
        st.markdown(
            '<div class="vazio">Selecione uma peça na tabela para editar ou excluir.</div>',
            unsafe_allow_html=True,
        )

    if st.session_state.get("aviso_peca_removida"):
        st.warning("A peça selecionada foi removida. Selecione outra peça.")
        st.session_state.aviso_peca_removida = False

# Logs de Auditoria
if aba_auditoria is not None:
    with aba_auditoria:
        st.subheader("Logs de Auditoria")
        col_filtro, col_limite, col_atualizar = st.columns([3, 1.2, 1.6], vertical_alignment="bottom")

        with col_filtro:
            filtro_resultado = st.segmented_control(
                "Resultado",
                ["Todos", "Sucesso", "Negado"],
                default="Todos",
                key="filtro_auditoria",
                on_change=registrar_atividade,
            ) or "Todos"

        with col_limite:
            limite = st.selectbox(
                "Registros",
                [25, 50, 100, 250],
                index=2,
                key="limite_auditoria",
                on_change=registrar_atividade,
            )

        with col_atualizar:
            st.button("🔄 Atualizar", key="atualizar_auditoria", on_click=registrar_atividade, width="stretch")

        response_auditoria = requisitar_api(
            "GET",
            "/auditoria",
            autenticada=True,
            verificar_status=False,
            params={"limite": limite},
        )

        logs = validar_resposta_json(
            response_auditoria,
            contexto="a lista de auditoria",
            tipo_esperado=list,
        )

        if logs is not None:
            campos_log = {
                "id", "usuario", "operacao", "recurso", "recurso_id",
                "data_hora", "resultado", "detalhes",
            }

            estrutura_valida = all(
                isinstance(log, dict) and campos_log.issubset(log)
                for log in logs
            )

            if not estrutura_valida:
                st.error("A API retornou um registro de auditoria incompleto ou inválido.")
            elif logs:
                try:
                    df_logs = pd.DataFrame(logs)

                    datas = pd.to_datetime(
                        df_logs["data_hora"],
                        utc=True,
                        errors="coerce",
                    )

                    if datas.isna().any():
                        raise ValueError("data inválida")

                    df_logs["data_hora"] = datas.dt.strftime("%d/%m/%Y %H:%M:%S")
                    df_logs = df_logs.rename(columns={
                        "id": "ID",
                        "usuario": "Usuário",
                        "operacao": "Operação",
                        "recurso": "Recurso",
                        "recurso_id": "ID Recurso",
                        "data_hora": "Data/Hora (UTC)",
                        "resultado": "Resultado",
                        "detalhes": "Detalhes",
                    })

                    df_logs = df_logs[[
                        "ID", "Data/Hora (UTC)", "Usuário", "Operação",
                        "Recurso", "ID Recurso", "Resultado", "Detalhes",
                    ]]

                    if filtro_resultado != "Todos":
                        df_logs = df_logs[df_logs["Resultado"].str.lower() == filtro_resultado.lower()]

                    def cor_resultado(valor):
                        if valor == "negado":
                            return "background-color: #fce4e1; color: #8d3026"
                        if valor == "sucesso":
                            return "background-color: #e2f4eb; color: #17613d"
                        return ""

                    st.dataframe(
                        df_logs.style.map(cor_resultado, subset=["Resultado"]),
                        hide_index=True, width="stretch", height=360,
                    )
                except (TypeError, ValueError, KeyError):
                    st.error("A API retornou datas ou dados inválidos na auditoria.")
            else:
                st.info("Ainda não existem registros de auditoria.")
