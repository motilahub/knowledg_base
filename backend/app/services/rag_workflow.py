import asyncio
from collections.abc import AsyncIterator
from typing import TypedDict
import uuid

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph

from app.core.config import get_settings
from app.schemas.rag import (
    RagAnswerResponse,
    RagHistoryMessage,
    RagQueryAnalysis,
    RagScopeAssessment,
)
from app.services.llm import LlmRequestError, chat_completion_stream
from app.services.query_scope import assess_query_scope
from app.services.query_understanding import understand_query
from app.services.rag import (
    PreparedAnswer,
    build_answer_response,
    prepare_answer,
    prepare_scope_rejection,
    rank_candidates,
    retrieve_candidates_for_query,
)
from app.services.retrieval import RetrievedChunk


class RagWorkflowState(TypedDict, total=False):
    knowledge_base_id: uuid.UUID
    knowledge_base_name: str
    knowledge_base_description: str | None
    query: str
    history: list[RagHistoryMessage]
    top_k: int | None
    scope_assessment: RagScopeAssessment
    query_analysis: RagQueryAnalysis
    candidates: list[RetrievedChunk]
    ranked: list[RetrievedChunk]
    rerank_applied: bool
    prepared: PreparedAnswer
    answer: str


async def execute_rag_workflow(
    knowledge_base_id: uuid.UUID,
    knowledge_base_name: str,
    knowledge_base_description: str | None,
    query: str,
    history: list[RagHistoryMessage],
    top_k: int | None,
) -> RagAnswerResponse:
    async for event, payload in stream_rag_workflow(
        knowledge_base_id,
        knowledge_base_name,
        knowledge_base_description,
        query,
        history,
        top_k,
    ):
        if event == 'workflow_result':
            prepared, answer, query_analysis, scope_assessment = payload
            return build_answer_response(
                prepared,
                answer,
                query_analysis,
                scope_assessment,
            )
    raise LlmRequestError('LangGraph 未返回完整回答。')


async def stream_rag_workflow(
    knowledge_base_id: uuid.UUID,
    knowledge_base_name: str,
    knowledge_base_description: str | None,
    query: str,
    history: list[RagHistoryMessage],
    top_k: int | None,
) -> AsyncIterator[tuple[str, object]]:
    final_state: RagWorkflowState | None = None
    initial_state: RagWorkflowState = {
        'knowledge_base_id': knowledge_base_id,
        'knowledge_base_name': knowledge_base_name,
        'knowledge_base_description': knowledge_base_description,
        'query': query,
        'history': history,
        'top_k': top_k,
    }
    async for mode, data in rag_workflow.astream(
        initial_state,
        stream_mode=['custom', 'values'],
    ):
        if mode == 'custom':
            yield data['event'], data['payload']
        elif mode == 'values':
            final_state = data
    if final_state is None:
        raise RuntimeError('LangGraph 未返回工作流结果。')
    yield 'workflow_result', (
        final_state['prepared'],
        final_state['answer'],
        final_state.get('query_analysis'),
        final_state['scope_assessment'],
    )


async def _assess_scope_node(state: RagWorkflowState) -> dict:
    _write_progress(1, '正在判断知识库范围')
    assessment = await assess_query_scope(
        state['query'],
        state['knowledge_base_name'],
        state['knowledge_base_description'],
        state['history'],
    )
    get_stream_writer()(
        {'event': 'scope_assessment', 'payload': assessment.model_dump(mode='json')}
    )
    _write_stage_detail(
        1,
        f'方向相关性 {round(assessment.relevance_score * 100)}%，'
        f'{"进入后续流程" if assessment.in_scope else "结束本次知识检索"}。'
        f'{assessment.reason}',
    )
    result: dict = {'scope_assessment': assessment}
    if not assessment.in_scope:
        prepared = prepare_scope_rejection(state['query'], assessment)
        result.update(
            {
                'prepared': prepared,
                'answer': prepared.immediate_answer or '',
            }
        )
        get_stream_writer()(
            {'event': 'delta', 'payload': {'content': prepared.immediate_answer or ''}}
        )
    return result


def _route_after_scope(state: RagWorkflowState) -> str:
    return 'continue' if state['scope_assessment'].in_scope else 'reject'


async def _understand_query_node(state: RagWorkflowState) -> dict:
    _write_progress(2, '正在理解问题语义')
    analysis = await understand_query(state['query'], state['history'])
    get_stream_writer()(
        {'event': 'query_analysis', 'payload': analysis.model_dump(mode='json')}
    )
    _write_stage_detail(2, f'规范问题：{analysis.normalized_query}')
    return {'query_analysis': analysis}


async def _retrieve_node(state: RagWorkflowState) -> dict:
    _write_progress(3, '正在召回知识点')
    analysis = state['query_analysis']
    queries = _retrieval_queries(analysis)
    results = await asyncio.gather(
        *[
            retrieve_candidates_for_query(state['knowledge_base_id'], query)
            for query in queries
        ]
    )
    candidates = _merge_candidates(results)
    _write_stage_detail(3, f'已召回 {len(candidates)} 个候选知识点。')
    return {'candidates': candidates}


async def _rerank_node(state: RagWorkflowState) -> dict:
    _write_progress(4, '正在进行 Rerank 重排')
    analysis = state['query_analysis']
    ranked, rerank_applied = await rank_candidates(
        analysis.normalized_query,
        state['candidates'],
        state['top_k'],
    )
    prepared = prepare_answer(
        state['query'],
        state['history'],
        ranked,
        rerank_applied,
    )
    ranking_method = 'Rerank' if rerank_applied else '向量分数'
    _write_stage_detail(
        4,
        f'{ranking_method}排序完成，选出 {len(ranked)} 个知识点，'
        f'最高相关性 {round(prepared.evaluation.max_relevance_score * 100)}%。',
    )
    return {
        'ranked': ranked,
        'rerank_applied': rerank_applied,
        'prepared': prepared,
    }


async def _generate_node(state: RagWorkflowState) -> dict:
    _write_progress(5, '正在生成回答')
    prepared = state['prepared']
    if prepared.immediate_answer is not None:
        get_stream_writer()(
            {'event': 'delta', 'payload': {'content': prepared.immediate_answer}}
        )
        _write_stage_detail(5, '已生成知识库直接结论。')
        return {'answer': prepared.immediate_answer}
    if prepared.request is None:
        raise LlmRequestError('回答请求未正确生成。')

    answer_parts: list[str] = []
    async for content in chat_completion_stream(prepared.request):
        answer_parts.append(content)
        get_stream_writer()({'event': 'delta', 'payload': {'content': content}})
    answer = ''.join(answer_parts).strip()
    if not answer:
        raise LlmRequestError('模型未返回回答内容。')
    _write_stage_detail(5, f'回答生成完成，共 {len(answer)} 个字符。')
    return {'answer': answer}


def _retrieval_queries(analysis: RagQueryAnalysis) -> list[str]:
    values = [
        analysis.original_query,
        analysis.normalized_query,
        *analysis.sub_queries,
    ]
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        query = value.strip()
        if query and query not in seen:
            result.append(query)
            seen.add(query)
    return result


def _merge_candidates(
    result_sets: list[list[RetrievedChunk]],
) -> list[RetrievedChunk]:
    settings = get_settings()
    merged: dict[uuid.UUID, RetrievedChunk] = {}
    for candidates in result_sets:
        for candidate in candidates:
            current = merged.get(candidate.chunk_id)
            if current is None or candidate.vector_score > current.vector_score:
                merged[candidate.chunk_id] = candidate
    return sorted(
        merged.values(),
        key=lambda item: item.vector_score,
        reverse=True,
    )[:settings.rag_retrieval_candidate_count]


def _write_progress(step: int, label: str) -> None:
    total_steps = 6
    get_stream_writer()(
        {
            'event': 'progress',
            'payload': {
                'step': step,
                'total': total_steps,
                'label': label,
                'status': 'active',
                'percent': round((step - 1) / total_steps * 100),
            },
        }
    )


def _write_stage_detail(step: int, detail: str) -> None:
    get_stream_writer()(
        {
            'event': 'stage_detail',
            'payload': {'step': step, 'detail': detail},
        }
    )


def _build_workflow():
    workflow = StateGraph(RagWorkflowState)
    workflow.add_node('assess_scope', _assess_scope_node)
    workflow.add_node('understand_query', _understand_query_node)
    workflow.add_node('retrieve', _retrieve_node)
    workflow.add_node('rerank', _rerank_node)
    workflow.add_node('generate', _generate_node)
    workflow.add_edge(START, 'assess_scope')
    workflow.add_conditional_edges(
        'assess_scope',
        _route_after_scope,
        {'continue': 'understand_query', 'reject': END},
    )
    workflow.add_edge('understand_query', 'retrieve')
    workflow.add_edge('retrieve', 'rerank')
    workflow.add_edge('rerank', 'generate')
    workflow.add_edge('generate', END)
    return workflow.compile(name='knowledge_base_rag')


rag_workflow = _build_workflow()
