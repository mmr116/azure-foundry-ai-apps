# Lab 2: Agent with instructions and memory
import os
from dotenv import load_dotenv
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import PromptAgentDefinition

load_dotenv()

AGENT_NAME = "ai103-study-coach"

project = AIProjectClient(
    endpoint=os.environ["PROJECT_ENDPOINT"],
    credential=DefaultAzureCredential(),
)

# 1. Create the agent in Foundry (or a new version if it already exists)
agent = project.agents.create_version(
    agent_name=AGENT_NAME,
    definition=PromptAgentDefinition(
        model=os.environ["MODEL_DEPLOYMENT"],
        instructions=(
            "You are my AI-103 study coach. "
            "Explain Azure AI concepts simply, in 3-5 sentences, "
            "and end with one short quiz question."
        ),
    ),
)
print(f"Agent ready: {agent.name} (version {agent.version})\n")

# 2. Get a client that talks to this agent
client = project.get_openai_client(agent_name=AGENT_NAME)

# 3. Start a conversation (Foundry remembers the history)
conversation = client.conversations.create()

# 4. First question
response = client.responses.create(
    conversation=conversation.id,
    input="What is a Foundry project?",
)
print("Coach:", response.output_text, "\n")

# 5. Follow-up: "it" only makes sense if the agent remembers turn 1
response = client.responses.create(
    conversation=conversation.id,
    input="How is it different from a Foundry resource?",
)
print("Coach:", response.output_text)