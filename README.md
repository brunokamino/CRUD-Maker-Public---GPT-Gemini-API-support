# CRUD Maker Starter

Crie protótipos locais com Python 3.12, sem instalar bibliotecas. Comece com dados fictícios. Os arquivos em blueprints são modelos de cadastro. O pacote não contém clientes, bancos, projetos hospedados, pagamentos, histórico de desenvolvimento ou contas. Os modelos de barbearia e oficina são cadastros básicos, sem a vitrine e sem a agenda especializada.

## Início rápido

```sh
git clone https://github.com/brunokamino/CRUD-Maker-Public---GPT-Gemini-API-support.git crud-maker
cd crud-maker
python iniciar.py --testar
python iniciar.py
```

Abra http://127.0.0.1:8000. Para usar o Gemini no terminal, encerre o servidor com Ctrl+C e execute `python iniciar.py --gemini`.

[Guia visual de início rápido](CRUD-Maker-Guia.png) · [Guia de configuração do ChatGPT e Gemini](CRUD-Maker-ChatGPT-Gemini.png)

## Começar

Extraia o ZIP em uma pasta nova e abra o terminal na pasta que contém iniciar.py. Em alguns sistemas, substitua python por python3 ou py -3.12.

1. Rode `python iniciar.py --testar`. O teste verifica a geração de arquivos dos seis destinos e a sintaxe Python. Os outros ambientes não são iniciados.
2. Rode `python iniciar.py` e abra http://127.0.0.1:8000. Para sair, use Ctrl+C. Troque a porta com `--porta 8081`.
3. Experimente `python iniciar.py blueprints/oficina.json` ou `python iniciar.py blueprints/brasa.json`.

## Adaptar pelo ChatGPT

Envie somente o JSON fictício de exemplo. Peça “Adapte para uma loja de livros. Mantenha as mesmas chaves e a versão 1. Use identificadores minúsculos sem acentos e tipos text, email, date, integer ou number. Responda só com JSON.” Confira a resposta e salve em meu.json sem cercas de Markdown. Rode `python iniciar.py meu.json`. O ChatGPT não acessa seu localhost nesse fluxo. O programa valida dados, sem executar código fornecido pelo chat.

## Migrar para uma pipeline local

Guarde seus modelos personalizados fora da pasta de exemplos e versionados em um repositório seu. Execute os testes antes de cada geração. Exemplo mínimo para um processo automatizado a partir da pasta do projeto.

```sh
python iniciar.py --testar && python iniciar.py meu.json --gerar --destino python
```

Destinos disponíveis em `--destino` ou na variável CRUD_TARGET incluem python, html, mobile, php, java e csharp. Cada destino tem um README com o comando de execução e os requisitos. A pasta dist separa saídas por nome, versão do conteúdo e destino. Alterar o modelo cria outra pasta sem migrar os registros. Preserve uma cópia dos seus dados antes de atualizar. Nunca execute pastas dist de terceiros.

## Usar após clonar

Abra a pasta do clone que contém iniciar.py.

```sh
python iniciar.py --testar
python iniciar.py --gemini
```

Informe o pedido e o nome de um modelo habilitado para a sua conta. Cole sua chave **somente no terminal local quando o programa solicitar a entrada oculta**. Ela vale apenas para aquela execução. Se preferir, configure GEMINI_MODEL e GEMINI_API_KEY no gerenciador de segredos da sua pipeline. Não use um arquivo de chaves no repositório. Se o terminal não permitir entrada oculta, o programa interrompe a operação.

Para combinar os serviços, instale o [Codex CLI](https://developers.openai.com/codex/cli/), rode `codex login` e selecione a conta ChatGPT. Use uma versão atual do CLI com suporte a exec e sandbox em modo de leitura.

| Comando | O que recebe o pedido |
| --- | --- |
| `python iniciar.py` | Apenas o computador, sem IA |
| `python iniciar.py --chatgpt` | Codex com login ChatGPT |
| `python iniciar.py --gemini` | Gemini com sua chave |
| `python iniciar.py --chatgpt --gemini` | Codex cria o modelo e Gemini revisa o pedido e a proposta |

Os provedores recebem o modelo de dados e o pedido. No modo combinado, o Google também recebe a proposta do Codex. Não envie registros reais. O uso está sujeito aos limites e custos das suas contas. Para revisar a saída antes de executar, acrescente `--gerar`. Os modelos são validados como dados. A análise do Gemini não autoriza funcionalidades inéditas.

## Pedir no ChatGPT Work com GitHub, sem rodar o terminal local

Este fluxo opcional usa a cópia **privada** do Starter no seu GitHub. Não funciona em repositório público. Não basta clonar para o computador. Se recebeu o ZIP, extraia e envie o conteúdo da pasta que contém iniciar.py à raiz do seu próprio repositório privado, com a branch main e a pasta .github incluída. Conecte a sua conta GitHub ao ChatGPT com acesso de escrita ao repositório escolhido.

1. Em Settings → Secrets and variables → Actions, crie o segredo **GEMINI_API_KEY** e, na aba Variables, a variável **GEMINI_MODEL** com o nome do modelo. Mantenha as permissões de escrita restritas a pessoas confiáveis.
2. Em um chat com permissão de escrita, peça “No meu repositório Starter, grave em pedidos/atual.txt uma única linha pedindo um cadastro de livros com título, autor e preço. Use um PR e não altere o workflow.” Use pedidos fictícios. O texto ficará no histórico do Git.
3. Confira o PR e faça o merge para main. O GitHub Actions envia o pedido ao Gemini. Em Actions → Gerar cadastro com Gemini, baixe o artefato cadastro em até três dias. Extraia e rode `python app.py` na pasta do projeto Python para abrir http://127.0.0.1:8000.
4. Se o ChatGPT só tiver leitura, use Actions → Gerar cadastro com Gemini → Run workflow e digite o pedido diretamente ali. A conversa comum não importa uma chave que esteja no seu PC.

O pacote não lê o repositório de origem. Para atualizar os modelos, extraia a nova edição em outra pasta e compare os JSON. O Starter aceita o contrato CRUD v1.
