# Lab 2: Agent with instructions and memory
import os
import time
from pathlib import Path
from openai import RateLimitError
from dotenv import load_dotenv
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

# 1. Create a vector store and upload the notes PDF into it
#    (Foundry splits the PDF into chunks and creates embeddings)
print("Uploading notes and building the search index...")
vector_store = openai.vector_stores.create(name="ai103-notes")
with NOTES_FILE.open("rb") as f:
    uploaded = openai.vector_stores.files.upload_and_poll(
        vector_store_id=vector_store.id,
        file=f,
    )
print(f"Indexed: {NOTES_FILE.name} (status: {uploaded.status})\n")

# 2. New version of the agent, now with the File Search tool
agent = project.agents.create_version(
    agent_name=AGENT_NAME,
    definition=PromptAgentDefinition(
        model=os.environ["MODEL_DEPLOYMENT"],
        instructions=(
            "You are my AI-103 study coach. "
            "Answer ONLY from my uploaded notes using file search. "
            "If the notes don't cover it, say 'Not in your notes.' "
            "Keep answers short."
        ),
        tools=[FileSearchTool(vector_store_ids=[vector_store.id])],
    ),
)
print(f"Agent ready: {agent.name} (version {agent.version})\n")

client = project.get_openai_client(agent_name=AGENT_NAME)
conversation = client.conversations.create()


def ask(question):
    print("You:  ", question)
    # Retry with a pause if we hit the tokens-per-minute limit (error 429)
    for attempt in range(3):
        try:
            response = client.responses.create(conversation=conversation.id, input=question)
            break
        except RateLimitError:
            if attempt == 2:
                raise
            print("       (rate limit hit - waiting 60 seconds, then retrying...)")
            time.sleep(60)
    print("Coach:", response.output_text)
    # Show which file the answer came from (citations)
    sources = set()
    for item in response.output:
        for part in getattr(item, "content", None) or []:
            for note in getattr(part, "annotations", None) or []:
                if getattr(note, "type", "") == "file_citation":
                    sources.add(getattr(note, "filename", None) or note.file_id)
    if sources:
        print("Source:", ", ".join(sources))
    print()


try:
    # Only your notes can answer these
    ask("What errors did I hit in the hello world lab, and how did I fix them?")
    ask("Which Azure region is my Foundry resource in?")
    time.sleep(30)  # give the per-minute token budget time to refill
    # Not in the notes: the agent should say so
    ask("What is the capital of Japan?")
finally:
    # 3. Clean up so nothing keeps costing money
    openai.vector_stores.delete(vector_store.id)
    openai.files.delete(uploaded.id)
    print("Cleaned up: vector store and uploaded file deleted.")