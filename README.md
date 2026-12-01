## Identificação

- **Aluno:** Jorge Zastrow Souza Santos
- **Instituição:** UNOESC — Ciência da Computação (6ª fase — Noturno)
- **Disciplina:** Aplicações Distribuídas (32788)

# Sistema Distribuído — Controle de Estoque de Peças Automotivas

Aplicação de controle de peças automotivas com interface web em Streamlit e API REST em
FastAPI. O sistema oferece cadastro, consulta, atualização e exclusão de peças, métricas de
estoque, autenticação por usuário e senha, controle de permissões e auditoria.

## Arquitetura

- **Interface:** Streamlit (`frontend_streamlit.py`), que consome a API por HTTP.
- **API:** FastAPI (`backend_fastapi.py`), com documentação OpenAPI em `/docs`.
- **Persistência:** SQLite, acessado por SQLModel/SQLAlchemy. O banco
  `estoque_pecas.db` é criado ao iniciar o backend.
- **Autenticação:** OAuth2 Password Flow e JWT HS256.
- **Sessões:** access token de 15 minutos, refresh token de 7 dias com rotação e
  encerramento por 30 minutos de inatividade.
- **Auditoria:** registros de login, renovação de token, logout, operações sobre peças e
  acessos negados.

## Modelo de dados

### Peça

| Campo | Tipo | Regras |
|---|---|---|
| `id` | inteiro | Chave primária, gerada pelo banco |
| `nome_peca` | texto | Obrigatório, 1–200 caracteres |
| `codigo_fabricante` | texto | Obrigatório, 1–80 caracteres |
| `valor_unitario` | decimal | Maior que zero, até 10 dígitos e 2 casas decimais |
| `qtd_estoque` | inteiro | Maior ou igual a zero |
| `valor_total` | decimal | Campo calculado na resposta: `valor_unitario * qtd_estoque` |

O banco também armazena usuários, refresh tokens e sessões, logs de auditoria e o controle
da carga inicial. Na primeira inicialização são cadastradas cinco peças de demonstração e a
conta administrativa inicial.

## API e permissões

As rotas protegidas recebem o cabeçalho `Authorization: Bearer <access_token>`.

| Método | Rota | Permissão | Uso |
|---|---|---|---|
| `GET` | `/` | Pública | Verifica se a API está disponível |
| `POST` | `/usuarios` | Pública | Cria usuário comum (`username`, `senha`) |
| `POST` | `/token` | Pública | Login OAuth2; recebe `username` e `password` como formulário |
| `POST` | `/refresh` | Refresh token | Renova e rotaciona os tokens (`refresh_token`) |
| `POST` | `/logout` | Refresh token | Encerra a sessão (`refresh_token`) |
| `GET` | `/me` | Access token | Retorna perfil, permissões e sessão atuais |
| `GET` | `/auditoria?limite=100` | `auditoria:read` | Consulta os registros de auditoria |
| `GET` | `/pecas` | `pecas:read` | Lista peças |
| `GET` | `/pecas/quantidade` | `pecas:read` | Retorna `quantidade_pecas` e `quantidade_total` |
| `GET` | `/pecas/valor-estoque` | `pecas:read` | Retorna valor total e moeda |
| `GET` | `/pecas/busca` | `pecas:read` | Filtra com `texto` e/ou `min_qtd_estoque` |
| `GET` | `/pecas/{id_peca}` | `pecas:read` | Consulta uma peça |
| `POST` | `/pecas` | `pecas:create` | Cadastra uma peça |
| `PUT` | `/pecas/{id_peca}` | `pecas:update` | Atualiza uma peça |
| `DELETE` | `/pecas/{id_peca}` | `pecas:delete` | Exclui uma peça |

O corpo de criação e atualização usa estes campos:

```json
{
  "nome_peca": "Filtro de óleo",
  "codigo_fabricante": "MANN-W712/95",
  "valor_unitario": "48.90",
  "qtd_estoque": 12
}
```

As operações de criação e atualização respondem com `mensagem` e `peca`; o objeto `peca`
inclui `id`, os campos enviados e o `valor_total` calculado.

### Perfis

- **Administrador:** `pecas:read`, `pecas:create`, `pecas:update`, `pecas:delete` e
  `auditoria:read`.
- **Usuário:** `pecas:read`, `pecas:create` e `pecas:update`.

## Requisitos

- Python 3.9 ou superior.
- Dependências listadas em `requirements.txt`.

## Instalação e execução

Clone o repositório público e entre na pasta do projeto:

```bash
git clone https://github.com/jzastrowss-cpu/sistema-distribuido-pecas.git
cd sistema-distribuido-pecas
```

É necessário ter Python 3.9 ou superior instalado. Crie o ambiente virtual e instale as
dependências conforme o sistema operacional.

### Windows (PowerShell)

```powershell
py -3.9 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Se o PowerShell bloquear a ativação do ambiente, abra o terminal usando o Python da pasta
`.venv` sem ativá-lo:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Mantenha dois terminais abertos na pasta do projeto. Com o ambiente virtual ativado em ambos,
inicie os serviços abaixo. Se não ativar o ambiente, use os executáveis diretamente:

| Sistema | Backend | Frontend |
|---|---|---|
| Windows | `.venv\Scripts\python.exe -m uvicorn backend_fastapi:app --reload` | `.venv\Scripts\python.exe -m streamlit run frontend_streamlit.py` |
| macOS | `.venv/bin/python -m uvicorn backend_fastapi:app --reload` | `.venv/bin/python -m streamlit run frontend_streamlit.py` |

**Terminal 1 — backend:**

```bash
python -m uvicorn backend_fastapi:app --reload
```

A API ficará disponível em <http://127.0.0.1:8000>; a documentação interativa fica em
<http://127.0.0.1:8000/docs>.

**Terminal 2 — frontend:**

```bash
python -m streamlit run frontend_streamlit.py
```

O painel ficará disponível em <http://localhost:8501>. O frontend usa por padrão
`http://127.0.0.1:8000` como endereço da API.

> O repositório do GitHub disponibiliza o código e estas instruções; ele não hospeda uma
> instância online da aplicação. Para avaliar o sistema interativamente, execute os dois
> serviços no computador local conforme os passos acima. O painel e a API serão acessíveis
> nesse computador pelas URLs locais indicadas.

## Credenciais de acesso

Em uma instalação nova, o login administrativo local é:

| Usuário | Senha | Perfil |
|---|---|---|
| `admin` | `admin123` | Administrador |

Essas credenciais padrão são apenas para desenvolvimento local. Configure credenciais
próprias antes de qualquer implantação compartilhada. A conta administrativa inicial pode
ser definida pelas variáveis de ambiente `ADMIN_USERNAME` e `ADMIN_INITIAL_PASSWORD`.
Usuários comuns também podem ser cadastrados pela tela de login.

O segredo JWT é configurado por `JWT_SECRET` e precisa ter pelo menos 32 bytes. O valor
padrão do código é exclusivamente local e não deve ser usado em implantação.

Exemplo para macOS/Linux, antes de iniciar o backend:

```bash
export ADMIN_USERNAME=admin
export ADMIN_INITIAL_PASSWORD='defina-uma-senha-forte'
export JWT_SECRET='defina-um-segredo-aleatorio-com-pelo-menos-32-bytes'
```

As variáveis são lidas na inicialização. A senha administrativa inicial só é aplicada
quando o backend cria a conta administrativa pela primeira vez.

## Estrutura

```text
.
├── backend_fastapi.py
├── frontend_streamlit.py
├── requirements.txt
├── README.md
└── .streamlit/
    └── config.toml
```

O arquivo `estoque_pecas.db` é criado ao iniciar o backend e está excluído do controle de
versão por `*.db` no `.gitignore`.
