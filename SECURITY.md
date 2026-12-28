# Configuração e segurança

## Segredos e criptografia

Gere segredos localmente e copie-os para `.env`, que não deve ser versionado:

```bash
python -m scripts.generate_keys
```

Configure também `DATABASE_URL` com o driver `postgresql+psycopg` e `REDIS_URL`.
A aplicação falha na inicialização se variáveis obrigatórias ou chaves forem inválidas.
`FIELD_ENCRYPTION_KEY` é uma chave AES-256-GCM em Base64 URL-safe (32 bytes decodificados);
`HMAC_PEPPER` e `JWT_SECRET_KEY` devem ter pelo menos 32 bytes.

Guarde as chaves fora do banco, em um gerenciador de segredos, e mantenha cópias
protegidas. Perder a chave de criptografia impede a leitura dos campos protegidos.
Trocar o pepper invalida índices cegos e hashes de refresh tokens existentes.
Rotação de chaves exige migração dedicada dos dados e não é automática.

O refresh token segue o requisito legado de oito dígitos, o que oferece somente
cerca de 26,6 bits de entropia. Rate limit com fail-closed, expiração, uso único e
revogação reduzem exposição; para produção, prefira elevar sua entropia antes de
disponibilizar refresh tokens fora de um ambiente controlado.

Cadastros públicos recebem somente o perfil `recenseador`. A atribuição inicial
dos demais perfis deve ser feita por um processo administrativo confiável; não
exponha atualização de papel de usuário a clientes não privilegiados.

## Dados anteriores

As migrações Alembic criam o esquema novo e não convertem automaticamente o banco
SQLite `auth_app.db` nem tabelas da implementação anterior. Faça backup protegido
e planeje uma migração de dados revisada antes de apontar para qualquer base antiga.
Não remova o banco SQLite original até validar a reconciliação de dados.

## Transporte e operação

Docker Compose é voltado ao desenvolvimento local. Em produção, termine TLS em um
proxy confiável, impeça acesso HTTP externo direto, configure `FORCE_HTTPS=true`,
use PostgreSQL com `sslmode=verify-full` e Redis com `rediss://`. O proxy precisa
encaminhar o esquema HTTPS de forma confiável para habilitar HSTS corretamente.
Redis armazena contadores de rate limit; dados pessoais não são colocados em cache.

## Execução local

```bash
cp .env.example .env
# Edite .env com credenciais reais e segredos gerados localmente.
docker compose up --build
```

A documentação interativa local fica em `http://127.0.0.1:8000/docs`. Ela lista
os nomes, finalidade e padrões das variáveis de configuração, sem mostrar valores
de segredos nem URLs de conexão. Para executar a API diretamente no host, use URLs de serviços acessíveis pelo host
(por exemplo, `localhost`) e inicialize com:

```bash
alembic upgrade head
uvicorn app.main:app --env-file .env --reload
```
