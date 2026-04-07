# Strands Demo

Bem-vindo ao **Strands Demo**, uma aplicação que integra repositórios do GitHub, análise com LLM (AWS Bedrock), e visualização em uma interface frontend. O projeto simula um ambiente de agendamento automático na AWS utilizando o LocalStack.

## 🔗 Arquitetura e Conexões (EventBridge, Strands e API Frontend)

O sistema foi arquitetado para automatizar a leitura e análise de repositórios usando a seguinte sequência de eventos:

1. **Amazon EventBridge (via LocalStack)**: Um *Scheduler* está configurado para disparar uma regra todos os dias às 18h UTC (CRON).
2. **AWS Lambda (via LocalStack)**: Quando a regra do EventBridge é acionada, ela executa uma função Lambda local (`analyze-trigger`).
3. **Backend API (Strands)**: A função Lambda faz uma requisição HTTP POST para a rota `/analyze/trigger` do Backend (FastAPI). Ao receber essa requisição, o backend aciona agentes de inteligência artificial (Bedrock) para processar os repositórios listados no `repos.json`, extrair dados do GitHub e gerar análises/resumos. Os resultados são cacheados e disponibilizados para o frontend.
4. **Frontend API (Next.js)**: A interface web em React/Next.js consome os dados expostos pelo Backend API. Quando o usuário acessa o frontend, ele lista as análises recém-geradas e o histórico dos repositórios.

Essa arquitetura desacopla a análise em background (disparada pelo EventBridge/Lambda) da visualização e interação do usuário (Frontend/Backend API).

---

## 📂 Estrutura do Projeto

O repositório está organizado da seguinte forma:

```text
strands_demo/
├── backend/            # API em Python (FastAPI), integrações LLM e agentes de análise.
│   ├── .env.example    # Exemplo de variáveis de ambiente para a API backend.
│   ├── api.py          # Definição das rotas da API.
│   ├── main.py         # Ponto de entrada do FastAPI.
│   ├── repos.json      # Lista de repositórios que serão monitorados/analisados.
│   └── ...
├── frontend/           # Interface gráfica web em Next.js e React.
│   ├── src/            # Código fonte da aplicação e componentes UI.
│   ├── Dockerfile      # Configuração para empacotar o frontend.
│   └── ...
├── infra/              # Configuração de Infraestrutura (EventBridge e Lambda).
│   ├── lambda_trigger.py   # O código da função Lambda que faz o POST no backend.
│   └── setup_scheduler.py  # Script em Python/boto3 para provisionar LocalStack.
└── docker-compose.yml  # Orquestração dos containers (Backend, Frontend, LocalStack e Setup).
```

---

## 🐳 Entendendo o Docker Compose

A aplicação é executada inteiramente em containers usando o `docker-compose.yml`. Ele orquestra os seguintes serviços:

- **`backend`**: Levanta o servidor FastAPI na porta `8000`. Ele possui volumes apontados para o arquivo `repos.json` e os certificados corporativos para as chamadas HTTPS (AWS/Bedrock). Lê as variáveis de ambiente do arquivo `./backend/.env`.
- **`frontend`**: Levanta a interface web Next.js na porta `3000`. Foi configurado para aguardar a saúde do `backend` (`depends_on: condition: service_healthy`) e se comunicar com ele através da rede interna do Docker (`strands-net`).
- **`localstack`**: Emula serviços da AWS localmente (Lambda, IAM e EventBridge/Events) na porta `4566`. É configurado com o executor de Lambda local para evitar pulls desnecessários de imagens e compartilha o socket do Docker.
- **`scheduler-setup`**: Um container efêmero e de configuração. Após o LocalStack e o Backend estarem saudáveis, ele executa o script `infra/setup_scheduler.py`. Esse script cria a Role, cria o ZIP da Lambda, configura o gatilho no EventBridge e faz o link entre eles dentro do LocalStack. Após a execução bem-sucedida, este container é encerrado automaticamente.

### 🔒 Certificados Corporativos (SSL/TLS)

Se você observar o `docker-compose.yml`, notará que a maioria dos containers injeta volumes apontando para os certificados SSL (`/etc/ssl/certs:/etc/ssl/certs:ro`) e define variáveis de ambiente como `AWS_CA_BUNDLE`, `REQUESTS_CA_BUNDLE` e `SSL_CERT_FILE`.

Isso foi configurado para permitir que o sistema funcione corretamente em redes corporativas com inspeção SSL, proxies e firewalls restritos. Como o projeto precisa fazer requisições HTTPS para a API do AWS Bedrock, GitHub e para o LocalStack internamente, a montagem desses certificados garante que bibliotecas Python (como `requests`, `boto3`/`botocore`) e o LocalStack (como curl e pip) estabeleçam conexões seguras sem falhar na verificação do certificado TLS corporativo.

---

## ⚙️ Variáveis de Ambiente e `env.example`

Para que o **backend** funcione corretamente (especialmente a conexão com a inteligência artificial da AWS Bedrock), ele requer um arquivo `.env` na pasta `backend/`. 

No repositório existe um arquivo de exemplo `backend/.env.example` com a seguinte estrutura:

```env
ENV=local
MODEL=anthropic.claude-3-haiku-20240307-v1:0
AWS_BEARER_TOKEN_BEDROCK=your_aws_bedrock_token_here
```

**Explicação das variáveis:**
- `ENV`: Define o ambiente de execução (`local`, `dev`, `prd`).
- `MODEL`: Especifica qual modelo do Bedrock deverá ser invocado pelos agentes.
- `AWS_BEARER_TOKEN_BEDROCK`: Credencial ou token necessário para fazer as requisições autenticadas na AWS Bedrock. Você deve fornecer sua chave verdadeira aqui para que as análises sejam processadas.

---

## 🧪 Dados Mock para Testes e Cache

Para facilitar o desenvolvimento e os testes locais sem a necessidade de um banco de dados complexo ou chamadas repetidas às APIs, o backend utiliza alguns arquivos JSON como armazenamento de estado e mock:

- **`backend/repos.json`**: Contém a lista de repositórios do GitHub (com seus respectivos links e branches) que o sistema deve monitorar. A função disparada pelo EventBridge lê este arquivo para saber quais projetos analisar. Você pode editar esse arquivo à vontade para testar com repositórios de sua preferência.
- **`backend/results_cache.json`**: Atua como um cache local (simulando um banco de dados) que armazena os resumos e as análises já processadas pelo LLM (Bedrock). Durante o desenvolvimento, isso é extremamente útil para carregar rapidamente o histórico no frontend e evitar fazer requisições repetidas (e custosas) à AWS para dados já analisados. Para forçar o sistema a gerar novas análises do zero, basta esvaziar ou excluir o conteúdo deste arquivo e disparar a rota `/analyze/trigger` novamente.

---

## 🚀 Como Rodar a Aplicação

Siga os passos abaixo para iniciar a aplicação na sua máquina:

1. **Clone o repositório** e entre na pasta do projeto:
   ```bash
   cd strands_demo
   ```

2. **Configure o arquivo de ambiente**:
   Copie o exemplo para o arquivo definitivo do backend:
   ```bash
   cp backend/.env.example backend/.env
   ```
   *Edite o arquivo `backend/.env` inserindo o seu token/chave de acesso ao AWS Bedrock e o modelo desejado.*

3. **Suba os containers com o Docker Compose**:
   O comando a seguir vai construir as imagens e iniciar todos os serviços:
   ```bash
   docker-compose up -d --build
   ```

4. **Acompanhe a inicialização**:
   Você pode verificar o log do container `scheduler-setup` para confirmar que o LocalStack configurou a regra no EventBridge e a Lambda com sucesso:
   ```bash
   docker-compose logs -f scheduler-setup
   ```

5. **Acesse as aplicações**:
   - **Interface Web (Frontend):** Abra no navegador [http://localhost:3000](http://localhost:3000)
   - **Documentação da API (Backend):** [http://localhost:8000/docs](http://localhost:8000/docs)
   - **LocalStack (Health):** [http://localhost:4566/_localstack/health](http://localhost:4566/_localstack/health)

Ao subir os containers, a regra agendada para as 18h UTC será registrada no LocalStack. Se quiser forçar a execução manualmente para fins de teste, você pode usar a interface de linha de comando (AWS CLI via localstack) ou simplesmente fazer um POST para `http://localhost:8000/analyze/trigger`.
