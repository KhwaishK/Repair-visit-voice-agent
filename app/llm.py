"""All model calls: structured extraction and FAQ answering (RAG)."""
import os
from functools import lru_cache
from typing import Literal, Optional
from pydantic import BaseModel, Field
from .data import FAQ

class Details(BaseModel):
    intent: Literal["proceed", "cancel", "not_home", "other_day", "unclear"]
    problem: Optional[str] = Field(None, description="appliance problem, in English")
    landmark: Optional[str] = None
    slot: Optional[Literal["09-11", "11-13", "14-16", "16-18"]] = Field(
        None, description="only if the customer clearly picks one slot")
    urgent: bool = Field(False, description="safety risk: smoke, burning, sparks, shock, gas")
    do_not_call: bool = False
    question: Optional[str] = Field(None, description="a question the customer asked, in English")
    confidence: float = Field(ge=0, le=1)

class Answer(BaseModel):
    found: bool = Field(description="true only if the context fully answers the question")
    answer: str

@lru_cache
def _limiter():
    """Keeps calls under Groq's free-plan per-minute limits."""
    from langchain_core.rate_limiters import InMemoryRateLimiter
    return InMemoryRateLimiter(requests_per_second=0.1)

def _model():
    from langchain.chat_models import init_chat_model
    return init_chat_model(os.environ["MODEL"], temperature=0, max_retries=5,
                           rate_limiter=_limiter())

def extract(text: str) -> Details:
    prompt = ("Extract details from a repair customer's reply (Hindi, English or mixed). "
              "Never guess. A vague time such as 'after lunch, maybe' means slot=null. "
              "A later statement overrides an earlier one.\nReply: " + text)
    return _model().with_structured_output(Details).invoke(prompt)

@lru_cache
def _store():
    from langchain.embeddings import init_embeddings
    from langchain_core.vectorstores import InMemoryVectorStore
    store = InMemoryVectorStore(init_embeddings(os.environ["EMBEDDINGS"]))
    store.add_texts(FAQ)
    return store

def answer_faq(question: str) -> Answer:
    context = "\n".join(d.page_content for d in _store().similarity_search(question, k=3))
    prompt = (f"Answer only from this context.\n{context}\n\nQuestion: {question}\n"
              "If the exact answer is missing, set found=false and mention only related listed charges.")
    return _model().with_structured_output(Answer).invoke(prompt)
