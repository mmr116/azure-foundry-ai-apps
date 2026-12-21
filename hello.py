# Lab 1: Hello world - one call to the model
import os
from dotenv import load_dotenv
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient

load_dotenv()  # reads .env

project = AIProjectClient(
    endpoint=os.environ["PROJECT_ENDPOINT"],
    credential=DefaultAzureCredential(),  # uses your az login
)
client = project.get_openai_client()

response = client.responses.create(
    model=os.environ["MODEL_DEPLOYMENT"],
    input="Say hello world in 3 languages",
)
print(response.output_text)