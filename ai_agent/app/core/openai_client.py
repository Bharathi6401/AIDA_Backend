import os

# Prevent Windows / httpx from injecting proxies
os.environ["HTTP_PROXY"] = ""
os.environ["HTTPS_PROXY"] = ""
os.environ["ALL_PROXY"] = ""
os.environ["NO_PROXY"] = "*"

from openai import OpenAI
from .config import settings

client = OpenAI(api_key=settings.gai_api_key)

def get_openai_client() -> OpenAI:
    return client

