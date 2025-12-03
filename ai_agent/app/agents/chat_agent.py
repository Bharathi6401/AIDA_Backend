from typing import TypedDict, Optional

from langgraph.graph import StateGraph, END

from app.core.config import settings
from app.core.openai_client import get_openai_client


class AgentState(TypedDict, total=False):
    question: str
    answer: Optional[str]

    # Token usage
    prompt_tokens: Optional[int]
    completion_tokens: Optional[int]
    total_tokens: Optional[int]


def llm_node(state: AgentState) -> AgentState:
    """Single-node agent: sends question to OpenAI GPT-4.1, gets answer + token usage."""
    client = get_openai_client()

    system_prompt = (
        "You are a helpful data analytics assistant. "
        "Explain things clearly and simply. "
        "If a question is about data or databases, explain what information "
        "you would need from the database."
    )

    response = client.chat.completions.create(
        model=settings.gai_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": state["question"]},
        ],
    )

    answer = response.choices[0].message.content

    state["prompt_tokens"] = response.usage.prompt_tokens
    state["completion_tokens"] = response.usage.completion_tokens
    state["total_tokens"] = response.usage.total_tokens

    return {"question": state["question"], "answer": answer, **state}


graph = StateGraph(AgentState)
graph.add_node("llm_node", llm_node)
graph.set_entry_point("llm_node")
graph.add_edge("llm_node", END)

app = graph.compile()

