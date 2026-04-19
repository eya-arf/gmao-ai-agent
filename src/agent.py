import logging
import os

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langgraph.prebuilt import create_react_agent

from src.tools import calculate_kpis, list_equipments, generate_alert_report

try:
    from langchain_groq import ChatGroq
except ImportError:
    ChatGroq = None

load_dotenv()
logger = logging.getLogger(__name__)

GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

tools = [calculate_kpis, list_equipments, generate_alert_report]

SYSTEM_PROMPT = (
    "Tu es un expert en GMAO et maintenance industrielle. "
    "Tu parles toujours en francais, de facon claire et professionnelle. "
    "Tu aides le responsable maintenance a detecter les derives de performance "
    "(MTBF, MTTR, disponibilite) et a prioriser les actions."
)

agent_executor = None


def _build_agent_executor():
    if ChatGroq is None:
        raise RuntimeError(
            "Le package langchain-groq est requis pour utiliser l'agent conversationnel."
        )

    llm = ChatGroq(model=GROQ_MODEL, temperature=0)
    return create_react_agent(
        model=llm,
        tools=tools,
        prompt=SYSTEM_PROMPT,
    )


def _get_agent_executor():
    global agent_executor
    if agent_executor is None:
        agent_executor = _build_agent_executor()
    return agent_executor

def run_agent(query: str):
    cleaned_query = (query or "").strip()
    if not cleaned_query:
        return "Veuillez formuler une question maintenance (ex: 'Genere un rapport d alertes')."

    if not os.getenv("GROQ_API_KEY"):
        return (
            "Aucune cle GROQ_API_KEY detectee. "
            "Les fonctions locales (KPI/alertes) restent utilisables depuis l'interface."
        )

    try:
        response = _get_agent_executor().invoke({"messages": [HumanMessage(content=cleaned_query)]})
        messages = response.get("messages", [])
        if not messages:
            return "Aucune reponse exploitable n'a ete produite."

        last_message = messages[-1]
        content = getattr(last_message, "content", "")
        if isinstance(content, list):
            text_chunks = [chunk.get("text", "") for chunk in content if isinstance(chunk, dict)]
            content = " ".join(part for part in text_chunks if part).strip()
        return content or "Aucune reponse exploitable n'a ete produite."
    except Exception as exc:
        logger.exception("Erreur pendant l'execution de l'agent")
        return f"Une erreur est survenue pendant l'analyse: {exc}"
