# Lab 5: Evaluation of the study coach
import os
import sys
import json
import time
from pathlib import Path
from dotenv import load_dotenv
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    FileSearchTool,
    PromptAgentDefinition,
    TestingCriterionAzureAIEvaluator,
)
from openai.types.eval_create_params import DataSourceConfigCustom

load_dotenv()

AGENT_NAME = "ai103-study-coach"
HERE = Path(__file__).parent
# Which notes PDF the coach searches. Pass another file name to compare:
#   python lab05_evaluate_coach.py Foundry-Agents-and-RAG-Learning-Notes.pdf
NOTES_FILE = HERE / (sys.argv[1] if len(sys.argv) > 1 else "Foundry-Hello-World-Learning-Notes.pdf")
EVAL_NAME = "Study coach evaluation (compare)"
TEST_FILE = HERE / "lab05_test_queries.jsonl"
JUDGE_MODEL = os.environ["MODEL_DEPLOYMENT"]  # the model that scores the answers

# The coach's instructions: change these later and re-run to compare scores
INSTRUCTIONS = (
    "You are my AI-103 study coach. "
    "Answer ONLY from my uploaded notes using file search. "
    "If the notes don't cover it, say 'Not in your notes.' "
    "Keep answers short."
)

project = AIProjectClient(
    endpoint=os.environ["PROJECT_ENDPOINT"],
    credential=DefaultAzureCredential(),
)
client = project.get_openai_client()

# ---------- 1. Set up the coach (same as Lab 4) ----------
print("Uploading notes and building the search index...")
vector_store = client.vector_stores.create(name="ai103-notes-eval")
with NOTES_FILE.open("rb") as f:
    uploaded = client.vector_stores.files.upload_and_poll(
        vector_store_id=vector_store.id, file=f
    )

agent = project.agents.create_version(
    agent_name=AGENT_NAME,
    definition=PromptAgentDefinition(
        model=os.environ["MODEL_DEPLOYMENT"],
        instructions=INSTRUCTIONS,
        tools=[FileSearchTool(vector_store_ids=[vector_store.id])],
    ),
)
print(f"Agent under test: {agent.name} (version {agent.version})")

try:
    # ---------- 2. Test data: one question per line ----------
    rows = [json.loads(line) for line in TEST_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    print(f"Loaded {len(rows)} test questions")

    data_source_config = DataSourceConfigCustom(
        type="custom",
        item_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "ground_truth": {"type": "string"},
            },
            "required": ["query"],
        },
        include_sample_schema=True,
    )

    # ---------- 3. Evaluators (AI judges) ----------
    def judge(name, evaluator, response="{{sample.output_text}}"):
        return TestingCriterionAzureAIEvaluator(
            type="azure_ai_evaluator",
            name=name,
            evaluator_name=evaluator,
            initialization_parameters={"deployment_name": JUDGE_MODEL},
            data_mapping={"query": "{{item.query}}", "response": response},
        )

    testing_criteria = [
        judge("Relevance", "builtin.relevance"),
        judge("Coherence", "builtin.coherence"),
        # output_items = the full agent response, including the file search results
        judge("Groundedness", "builtin.groundedness", "{{sample.output_items}}"),
        judge("Task Adherence", "builtin.task_adherence", "{{sample.output_items}}"),
    ]

    # Reuse ONE evaluation, so every run lands side by side in the portal
    evaluation = next((e for e in client.evals.list() if e.name == EVAL_NAME), None)
    if evaluation:
        print(f"Adding a run to existing evaluation: {EVAL_NAME}")
    else:
        evaluation = client.evals.create(
            name=EVAL_NAME,
            data_source_config=data_source_config,
            testing_criteria=testing_criteria,
        )
        print(f"Created evaluation: {EVAL_NAME}")

    # ---------- 4. Run: Foundry sends each question to the agent, then scores the answers ----------
    eval_run = client.evals.runs.create(
        eval_id=evaluation.id,
        name=f"Coach v{agent.version} - {NOTES_FILE.stem[:30]}",
        data_source={
            "type": "azure_ai_target_completions",
            "source": {
                "type": "file_content",
                "content": [{"item": row} for row in rows],
            },
            "input_messages": {
                "type": "template",
                "template": [
                    {"type": "message", "role": "user",
                     "content": {"type": "input_text", "text": "{{item.query}}"}}
                ],
            },
            "target": {
                "type": "azure_ai_agent",
                "name": AGENT_NAME,
                "version": str(agent.version),
            },
        },
    )
    print(f"Evaluation run started: {eval_run.id}")
    print("This usually takes a few minutes...")

    while True:
        run = client.evals.runs.retrieve(run_id=eval_run.id, eval_id=evaluation.id)
        if run.status in ("completed", "failed", "canceled"):
            break
        print(f"  status: {run.status}")
        time.sleep(15)

    # ---------- 5. Results ----------
    print(f"\nStatus: {run.status}")
    counts = getattr(run, "result_counts", None)
    if counts:
        print(f"Rows: {counts.total} total, {counts.passed} passed, "
              f"{counts.failed} failed, {counts.errored} errored")
    for crit in getattr(run, "per_testing_criteria_results", None) or []:
        print(f"  {crit.testing_criteria}: {crit.passed} passed, {crit.failed} failed")

    print("\nPer question:")
    for item in client.evals.runs.output_items.list(run_id=eval_run.id, eval_id=evaluation.id):
        query = (getattr(item, "datasource_item", None) or {}).get("query", "?")
        scores = []
        for r in getattr(item, "results", None) or []:
            r = r if isinstance(r, dict) else r.model_dump()
            scores.append(f"{r.get('name')}={r.get('score')}")
        print(f"- {query[:60]}\n    " + ", ".join(scores))

    print(f"\nFull report in the portal: {run.report_url}")

finally:
    # ---------- 6. Clean up ----------
    client.vector_stores.delete(vector_store.id)
    client.files.delete(uploaded.id)
    print("Cleaned up: vector store and uploaded file deleted.")