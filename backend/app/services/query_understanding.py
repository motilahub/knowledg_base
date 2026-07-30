import json
import logging

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.prompt_values import ChatPromptValue
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.schemas.chat import ChatMessage, ChatRequest
from app.schemas.rag import RagHistoryMessage, RagQueryAnalysis
from app.services.llm import chat_completion

logger = logging.getLogger(__name__)


class QueryUnderstandingError(RuntimeError):
    pass


class QueryUnderstandingPayload(BaseModel):
    normalized_query: str
    intents: list[str] = Field(default_factory=list)
    entities: dict[str, str] = Field(default_factory=dict)
    sub_queries: list[str] = Field(default_factory=list)
    needs_clarification: bool = False
    clarification_question: str | None = None
    confidence: float = Field(ge=0, le=1)


async def understand_query(
    query: str,
    history: list[RagHistoryMessage],
) -> RagQueryAnalysis:
    settings = get_settings()
    if not settings.rag_query_understanding_enabled:
        return _fallback_analysis(query)

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                'system',
                '你是政策知识库的查询理解器，只分析用户的检索意图，不回答问题。'
                '结合对话历史补全“这个项目”“该公告”等指代，保留原问题中的'
                '机构、人名、数字、日期、否定和比较关系。不得引入用户未表达的'
                '事实。将复合问题拆成不超过 {max_sub_queries} 个可独立检索的子问题。'
                '如果无法可靠判断用户指代或核心诉求，设置 needs_clarification=true '
                '并给出一个简短追问。只返回 JSON 对象，不要返回 Markdown '
                '代码块或解释。\n{format_instructions}',
            ),
            (
                'human',
                '最近对话：\n{history_context}\n\n客户原始问题：{query}',
            ),
        ]
    ).partial(
        format_instructions=json.dumps(
            QueryUnderstandingPayload.model_json_schema(),
            ensure_ascii=False,
            separators=(',', ':'),
        ),
        max_sub_queries=str(settings.rag_query_understanding_max_sub_queries),
    )
    chain = prompt | RunnableLambda(_invoke_model) | RunnableLambda(_parse_payload)
    try:
        payload = await chain.ainvoke(
            {
                'history_context': _history_context(history),
                'query': query,
            }
        )
        return _normalize_analysis(query, payload)
    except Exception as exc:
        if settings.rag_query_understanding_fallback_enabled:
            logger.warning('问题语义理解失败，回退使用原始问题：%s', exc)
            return _fallback_analysis(query)
        raise QueryUnderstandingError(f'问题语义理解失败：{exc}') from exc


async def _invoke_model(prompt_value: ChatPromptValue) -> str:
    settings = get_settings()
    role_map = {'human': 'user', 'ai': 'assistant', 'system': 'system'}
    messages = [
        ChatMessage(
            role=role_map.get(message.type, 'user'),
            content=str(message.content),
        )
        for message in prompt_value.to_messages()
    ]
    response = await chat_completion(
        ChatRequest(
            messages=messages,
            temperature=settings.rag_query_understanding_temperature,
        )
    )
    return response.content


def _parse_payload(content: str) -> QueryUnderstandingPayload:
    start = content.find('{')
    end = content.rfind('}')
    if start < 0 or end < start:
        raise QueryUnderstandingError('语义理解未返回 JSON 对象。')
    try:
        return QueryUnderstandingPayload.model_validate_json(content[start:end + 1])
    except (json.JSONDecodeError, ValueError) as exc:
        raise QueryUnderstandingError('语义理解 JSON 解析失败。') from exc


def _history_context(history: list[RagHistoryMessage]) -> str:
    settings = get_settings()
    history_limit = settings.rag_query_understanding_history_max_messages
    if history_limit == 0 or not history:
        return '无'
    selected = history[-history_limit:]
    lines = [
        f"{'客户' if message.role == 'user' else '助手'}：{message.content}"
        for message in selected
    ]
    content = '\n'.join(lines)
    return content[-settings.rag_query_understanding_history_max_chars:]


def _normalize_analysis(
    query: str,
    payload: QueryUnderstandingPayload,
) -> RagQueryAnalysis:
    settings = get_settings()
    normalized_query = payload.normalized_query.strip() or query
    sub_queries = _unique_non_empty(payload.sub_queries)
    clarification_question = (
        payload.clarification_question.strip()
        if payload.clarification_question
        else None
    )
    return RagQueryAnalysis(
        original_query=query,
        normalized_query=normalized_query,
        intents=_unique_non_empty(payload.intents),
        entities={
            key.strip(): value.strip()
            for key, value in payload.entities.items()
            if key.strip() and value.strip()
        },
        sub_queries=sub_queries[:settings.rag_query_understanding_max_sub_queries],
        needs_clarification=payload.needs_clarification,
        clarification_question=clarification_question,
        confidence=payload.confidence,
    )


def _fallback_analysis(query: str) -> RagQueryAnalysis:
    return RagQueryAnalysis(
        original_query=query,
        normalized_query=query,
        confidence=0,
        fallback_used=True,
    )


def _unique_non_empty(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        normalized = value.strip()
        if normalized and normalized not in seen:
            result.append(normalized)
            seen.add(normalized)
    return result
