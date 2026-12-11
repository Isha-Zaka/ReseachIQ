from langchain_google_genai import ChatGoogleGenerativeAI
from app.config import MODEL_NAME


def get_model():
    return ChatGoogleGenerativeAI(
        model=MODEL_NAME,
        temperature=0,
        max_retries=2,
    )
