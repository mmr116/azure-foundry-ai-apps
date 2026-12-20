# foundry-hello

An app with **Microsoft Foundry**: a small Python script that sends a prompt to a model deployed in a Foundry project and prints the reply.

Part of my study for the **Microsoft AI-103** exam (*Developing AI Apps and Agents on Azure*).

## What it does

```
$ python hello.py
Hello world in 3 languages:
- English: Hello, world!
- Spanish: ¡Hola, mundo!
- French: Bonjour, le monde!
```

## How it works

```
hello.py  ──(Entra ID sign-in)──▶  Foundry project endpoint  ──▶  model deployment (gpt-5.4-mini)
```

- **`AIProjectClient`** (from `azure-ai-projects`) connects to the Foundry project.
- **`DefaultAzureCredential`** signs in with your Azure identity (`az login`), so **no API keys** are used.
- **`get_openai_client()` + `responses.create()`** sends the prompt to the model deployment.
- Settings are kept in a local **`.env`** file, which is excluded from Git.

## Azure setup

| Item | Value |
|---|---|
| Foundry project | foundry-hello |
| Model | `gpt-5.4-mini` |
| Deployment type | Global Standard (pay per use) |
| Guardrail | DefaultV2 content filter |

## Prerequisites

- Python 3.10+
- Azure CLI
- An Azure subscription with a Foundry project and a deployed chat model
- Your account needs access to the Foundry project (for example, the *Azure AI User* role)

## Setup

```bash
git clone https://github.com/mmr116/foundry-hello.git
cd foundry-hello

python -m venv .venv
source .venv/Scripts/activate      # Git Bash on Windows
# .venv\Scripts\activate           # PowerShell / cmd

pip install "azure-ai-projects>=2.3.0" azure-identity python-dotenv
az login
```

Create a `.env` file in the project folder:

```
PROJECT_ENDPOINT=https://<resource-name>.services.ai.azure.com/api/projects/<project-name>
MODEL_DEPLOYMENT=<your-deployment-name>
```

The project endpoint is on the Foundry portal **Home** page. The deployment name is under **Models**.

## Run

```bash
python hello.py
```

## Troubleshooting

| Error | Fix |
|---|---|
| `No module named 'dotenv'` | Activate the virtual environment first: `source .venv/Scripts/activate` |
| `Request URL is missing an 'http://' or 'https://' protocol` | `.env` is missing, unsaved, or `PROJECT_ENDPOINT` doesn't start with `https://` |
| Authentication or permission errors | Run `az login` again (use `--tenant <tenant-id>` if MFA is required) |

## Security and cost notes

- `.env` and `.venv/` are listed in `.gitignore` and never committed.
- No keys in code. Authentication uses Microsoft Entra ID.
- A Global Standard deployment costs nothing while idle. You pay per token used.
- To remove everything, delete the Azure resource group that holds the Foundry resource.

## Next steps

- [ ] Create an agent with instructions and a multi-turn conversation
- [ ] Add a tool (for example, Code Interpreter)
- [ ] Add RAG with Azure AI Search
