# foundry-hello

A step-by-step learning project with **Microsoft Foundry**. It starts with a single call to an AI model and ends with an interactive study-coach chat app that answers questions from your own notes (RAG).

## Learning path

Each step is a separate script that runs on its own. Do them in order. Each one adds **one** new idea to the previous step.

| Step | File | You build | New concepts |
|---|---|---|---|
| 0 | [`hello.py`](hello.py) | One question to a model | Project endpoint, Entra ID sign-in, Responses API |
| 1 | [`agent.py`](agent.py) | A study-coach agent | Agents, instructions, multi-turn conversations |
| 2 | [`rag_agent.py`](rag_agent.py) | The coach answers from your PDF | RAG, File Search, vector stores, citations, grounding |
| 3 | [`chat_coach.py`](chat_coach.py) | An interactive chat app | Set up → loop → clean up, token growth, rate limits |

```
Step 0: you ──▶ model                       (ask once, it forgets)
Step 1: you ──▶ agent ──▶ model             (job description + memory)
Step 2: you ──▶ agent ──▶ File Search ──▶ your notes ──▶ model   (answers from your notes)
Step 3: same as step 2, in a chat loop      (keep talking until "exit")
```

---

## Before you start

### 1. Azure setup (Foundry portal: ai.azure.com)

1. Create a **Foundry project**.
2. Deploy a small chat model, for example `gpt-5.4-mini`:
   - **Deployment type:** Global Standard (pay per token, nothing while idle)
   - **Tokens per Minute Rate Limit:** at least **50,000 / 100,000** (steps 2–3 use many tokens per call)
   - **Guardrails:** DefaultV2 (default content filter)
3. Copy the **Project endpoint** from the project **Home** page and the **deployment name** from **Models**.

Your account needs access to the project (the *Foundry User* role, previously *Azure AI User*). As the subscription owner you usually have this already.

### 2. Local setup

Requires Python 3.10+, the Azure CLI and Git.

```bash
git clone https://github.com/mmr116/foundry-hello.git
cd foundry-hello

python -m venv .venv
source .venv/Scripts/activate      # Git Bash on Windows
# .venv\Scripts\activate           # PowerShell / cmd
# source .venv/bin/activate        # macOS / Linux

pip install "azure-ai-projects>=2.3.0" azure-identity python-dotenv
az login                           # add --tenant <tenant-id> if MFA is required
```

### 3. Create a `.env` file in the project folder

```
PROJECT_ENDPOINT=https://<resource-name>.services.ai.azure.com/api/projects/<project-name>
MODEL_DEPLOYMENT=<your-deployment-name>
```

`.env` is listed in `.gitignore`, so it never goes to GitHub.

### 4. For steps 2 and 3: add a PDF of notes

Put any PDF in the project folder and name it `Foundry-Hello-World-Learning-Notes.pdf`, or change `NOTES_FILE` at the top of `rag_agent.py` and `chat_coach.py`. PDFs are excluded by `.gitignore`.

> Every time you open a new terminal: `cd foundry-hello && source .venv/Scripts/activate`

---

## Step 0: Hello world (`hello.py`)

**Goal:** call a deployed model from code.

```bash
python hello.py
```

```
Hello world in 3 languages:
- English: Hello, world!
- Spanish: ¡Hola, mundo!
- French: Bonjour, le monde!
```

**How it works:** the same four-part pattern is used in every later step.

```
WHERE (endpoint) → WHO (credential) → CLIENT → CALL (deployment + prompt)
```

- `AIProjectClient(endpoint, credential)` connects to the Foundry project.
- `DefaultAzureCredential()` signs in with your `az login` identity, so **no API keys** are needed.
- `get_openai_client()` returns a client already pointed at the project.
- `responses.create(model=<deployment name>, input=<prompt>)` sends the prompt.

---

## Step 1: An agent with memory (`agent.py`)

**Goal:** give the model a job description and a conversation that remembers.

```bash
python agent.py
```

```
Agent ready: ai103-study-coach (version 1)
Coach: A Foundry project is a workspace for ... Quiz: ...
Coach: The project is the workspace; the resource is the infrastructure ...
```

**What's new:**

- `project.agents.create_version(...)` saves an **agent** in Foundry with a name, model and **instructions**. Each run creates a new version. You can see it under **Agents** in the portal.
- `get_openai_client(agent_name=...)` returns a client bound to that agent.
- `conversations.create()` starts a **conversation**. Foundry keeps the history, so the follow-up question ("How is *it* different…") is understood.

---

## Step 2: RAG with File Search (`rag_agent.py`)

**Goal:** make the coach answer from **your** document instead of general knowledge.

```bash
python rag_agent.py
```

```
Indexed: Foundry-Hello-World-Learning-Notes.pdf (status: completed)
You:   Which Azure region is my Foundry resource in?
Coach: West US 3.
Source: Foundry-Hello-World-Learning-Notes.pdf
You:   What is the capital of Japan?
Coach: Not in your notes.
Cleaned up: vector store and uploaded file deleted.
```

**What's new:**

1. `vector_stores.create()` and `vector_stores.files.upload_and_poll()` upload the PDF. Foundry splits it into chunks and creates embeddings.
2. `FileSearchTool(vector_store_ids=[...])` lets the agent **retrieve** relevant chunks before answering (**R**etrieval-**A**ugmented **G**eneration).
3. Answers include **citations** (`Source: ...`).
4. The instructions keep the agent **grounded**: if the notes don't cover something, it says so instead of guessing.
5. A `finally:` block deletes the vector store and file, so nothing keeps costing money.

---

## Step 3: Interactive chat (`chat_coach.py`)

**Goal:** turn the RAG agent into a real chat app.

```bash
python chat_coach.py
```

```
Ready! Agent: ai103-study-coach (version 6)
You: What is the difference between Global Standard and Provisioned?
Coach: Global Standard is pay per token ...; Provisioned (PTU) bills hourly ...
Source: Foundry-Hello-World-Learning-Notes.pdf
(tokens this turn: 5557)
You: exit
Cleaned up: vector store and uploaded file deleted. Bye!
```

**What's new:**

- The app has three parts: **set up once → chat loop → clean up always** (also on Ctrl + C).
- `(tokens this turn: …)` grows with every turn (about 5.5K → 9K → 12.5K → 16K), because each call resends the **whole conversation** plus the retrieved chunks. That's why real chat apps start new sessions or trim history.
- Calls that hit the rate limit (HTTP **429**) are **retried after a pause**.

---

## Lessons learned

- **Same pattern everywhere:** endpoint → identity → client → call. Agents and RAG add features on top.
- **Deploy before you call.** `model=` takes the **deployment name**, and the deployment type decides billing.
- **Identity, not keys:** `DefaultAzureCredential` works locally (`az login`) and in Azure (managed identity) with no code change.
- **RAG uses many more input tokens** than a plain prompt. In my runs, input was about 26 times the output.
- **429 = tokens-per-minute limit.** Raise the deployment's TPM limit (it's a speed limit, not a price) and retry with backoff.
- **Instructions aren't always enough.** A "quiz me" mode in the instructions was ignored by the small model. Put critical flow (modes, routing) in **code**, and use instructions for tone and rules.

## Troubleshooting

| Error | Fix |
|---|---|
| `No module named 'dotenv'` | Activate the virtual environment: `source .venv/Scripts/activate` |
| `Request URL is missing an 'http://' or 'https://' protocol` | `.env` is missing or unsaved, or `PROJECT_ENDPOINT` doesn't start with `https://` |
| `AADSTS50076` / *No subscriptions found* | MFA required: `az login --tenant <tenant-id>` |
| `429 ... exceeded token rate limit` | Increase **Tokens per Minute Rate Limit** on the deployment (50K+), or wait a minute |
| `FileNotFoundError` for the PDF | Add your PDF (see *Before you start → step 4*) |
| `403` when uploading files | Your account may need *Storage Blob Data Contributor* on the project's storage account |

## Security and cost

- `.env`, `.venv/` and `*.pdf` are in `.gitignore`. No keys are in the code.
- A Global Standard deployment costs nothing while idle; you pay per token. All four steps together cost a few cents.
- File Search adds a small storage charge. The scripts delete the vector store and file when they finish.
- Watch usage in the Foundry portal under **Monitor → Cost** (data can lag up to 24 hours).
- To remove everything, delete the Azure **resource group** that holds the Foundry resource.

## Next steps

- [x] Call a model from code
- [x] Create an agent with instructions and a multi-turn conversation
- [x] Add RAG with File Search
- [x] Interactive chat loop
- [ ] Tracing with Application Insights
- [ ] Full RAG with Azure AI Search (chunking, vector and hybrid search)
- [ ] Evaluations (groundedness, relevance)
