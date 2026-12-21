# Lab 4: Interactive chat loop
import os
import time
from pathlib import Path
from dotenv import load_dotenv
from openai import RateLimitError
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import FileSearchTool, PromptAgentDefinition

load_dotenv()

AGENT_NAME = "ai103-study-coach"
NOTES_FILE = Path(__file__).parent / "Foundry-Hello-World-Learning-Notes.pdf"

project = AIProjectClient(
    endpoint=os.environ["PROJECT_ENDPOINT"],
    credential=DefaultAzureCredential(),
)
openai = project.get_openai_client()

# ---------- 1. SET UP (once) ----------
print("Setting up: uploading notes and building the search index...")
vector_store = openai.vector_stores.create(name="ai103-notes")
with NOTES_FILE.open("rb") as f:
    uploaded = openai.vector_stores.files.upload_and_poll(
        vector_store_id=vector_store.id,
        file=f,
    )

agent = project.agents.create_version(
    agent_name=AGENT_NAME,
    definition=PromptAgentDefinition(
        model=os.environ["MODEL_DEPLOYMENT"],
        instructions=(
            "You are my AI-103 study coach. Use file search over my uploaded notes. "
            "You have two modes. "
            "ANSWER mode (default): answer my question briefly, only from the notes. "
            "If the notes don't cover it, say 'Not in your notes.' "
            "QUIZ mode: when I ask to be quizzed in any wording, do NOT explain anything. "
            "Ask ONE new question based on the notes, then wait for my reply. "
            "When I reply, say 'Correct' or 'Not quite', give the right answer in one line, "
            "then ask the next question. Return to ANSWER mode when I ask a normal question."
        ),
        tools=[FileSearchTool(vector_store_ids=[vector_store.id])],
    ),
)
client = project.get_openai_client(agent_name=AGENT_NAME)
conversation = client.conversations.create()


def ask(question):
    """Send one question; retry with a pause if we hit the rate limit (429)."""
    for attempt in range(3):
        try:
            return client.responses.create(conversation=conversation.id, input=question)
        except RateLimitError:
            if attempt == 2:
                raise
            print("       (rate limit hit - waiting 60 seconds, then retrying...)")
            time.sleep(60)


def sources_of(response):
    """Collect the file names the answer cited."""
    found = set()
    for item in response.output:
        for part in getattr(item, "content", None) or []:
            for note in getattr(part, "annotations", None) or []:
                if getattr(note, "type", "") == "file_citation":
                    found.add(getattr(note, "filename", None) or note.file_id)
    return found


print(f"Ready! Agent: {agent.name} (version {agent.version})")
print("Ask about your notes, or type 'quiz me'. Type 'exit' to quit.\n")

# ---------- 2. CHAT LOOP (repeat) ----------
try:
    while True:
        question = input("You: ").strip()
        if not question:
            continue
        if question.lower() in ("exit", "quit", "bye"):
            break

        response = ask(question)
        print("Coach:", response.output_text)

        sources = sources_of(response)
        if sources:
            print("Source:", ", ".join(sources))

        # Watch this number grow: each turn resends the whole conversation
        usage = getattr(response, "usage", None)
        if usage:
            print(f"(tokens this turn: {usage.total_tokens})")
        print()

except KeyboardInterrupt:
    print("\n(Ctrl + C pressed)")

# ---------- 3. CLEAN UP (always) ----------
finally:
    openai.vector_stores.delete(vector_store.id)
    openai.files.delete(uploaded.id)
    print("Cleaned up: vector store and uploaded file deleted. Bye!")