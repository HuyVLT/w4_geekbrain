import boto3
from botocore.config import Config
import json
import sqlite3
import requests
import sys
import os
import io
import re

# Force stdout/stderr to be UTF-8 to prevent charmap encoding errors on Windows
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
if sys.stderr.encoding != 'utf-8':
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

KB_ID = "EUIT8XLY2V"
REGION = "us-east-1"
# Nova Lite: best balance of speed + tool use support for this project
MODEL_ID = "amazon.nova-lite-v1:0"

DB_PATH = "c:/Project Web/xbrain-learners/w4-geekbrain/geekbrain.db"
API_URL = "http://localhost:8000"

# Boto3 timeout config — prevents hanging indefinitely on slow/unresponsive Bedrock
BEDROCK_CONFIG = Config(
    read_timeout=45,       # Max 45s waiting for model response
    connect_timeout=10,    # Max 10s to establish connection
    retries={"max_attempts": 1}  # No retries — fail fast
)

# Initializing clients
try:
    bedrock = boto3.client("bedrock-runtime", region_name=REGION, config=BEDROCK_CONFIG)
    kb = boto3.client("bedrock-agent-runtime", region_name=REGION, config=BEDROCK_CONFIG)
except Exception as e:
    print(f"Error initializing boto3 clients: {e}")
    sys.exit(1)

# ==========================================
# Tool Functions (Python implementations)
# ==========================================

def list_services():
    """List all monitored services."""
    try:
        r = requests.get(f"{API_URL}/services", timeout=5)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": f"Failed to connect to Monitoring API. Ensure it is running on port 8000. Error: {e}"}

def get_service_status(service_name):
    """Get live operational status for a service."""
    try:
        r = requests.get(f"{API_URL}/status/{service_name}", timeout=5)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": f"Failed to get status for {service_name}. Error: {e}"}

def get_service_metrics(service_name):
    """Get live performance metrics for a service."""
    try:
        r = requests.get(f"{API_URL}/metrics/{service_name}", timeout=5)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": f"Failed to get metrics for {service_name}. Error: {e}"}

def get_incident_history(service_name=None):
    """Get historical incidents list, optionally filtered by service."""
    try:
        url = f"{API_URL}/incidents/{service_name}" if service_name else f"{API_URL}/incidents"
        r = requests.get(url, timeout=5)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": f"Failed to get incident history. Error: {e}"}

def compare_services_metrics(metric_name):
    """Compare a specific metric across all services."""
    services = ["PaymentGW", "OrderSvc", "AuthSvc", "NotificationSvc", "ReportingSvc", "FraudDetector"]
    comparison = {}
    for s in services:
        metrics = get_service_metrics(s)
        if "error" in metrics:
            return metrics
        # Extract specific metric
        if metric_name == "latency_p99_ms":
            val = metrics.get("latency_ms", {}).get("p99")
        else:
            val = metrics.get(metric_name)
        comparison[s] = val
    return {"metric": metric_name, "comparison": comparison}

def query_database(sql_query):
    """Execute a SELECT SQL query on the SQLite database (read-only)."""
    cleaned = sql_query.strip().lower()
    if not cleaned.startswith("select"):
        return {"error": "Only SELECT queries are allowed."}
    
    conn = None
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(sql_query)
        rows = cur.fetchall()
        result = [dict(row) for row in rows]
        return {"query": sql_query, "rows": result, "row_count": len(result)}
    except Exception as e:
        return {"error": f"SQL execution error: {e}"}
    finally:
        if conn:
            conn.close()

def execute_tool(name, args):
    """Route tool calls from LLM to Python functions."""
    if name == "list_services":
        return list_services()
    elif name == "get_service_status":
        return get_service_status(args.get("service_name"))
    elif name == "get_service_metrics":
        return get_service_metrics(args.get("service_name"))
    elif name == "get_incident_history":
        return get_incident_history(args.get("service_name"))
    elif name == "compare_services_metrics":
        return compare_services_metrics(args.get("metric_name"))
    elif name == "query_database":
        return query_database(args.get("sql_query"))
    else:
        raise ValueError(f"Unknown tool: {name}")

# ==========================================
# Tool Schemas for Bedrock Converse API
# ==========================================

TOOL_CONFIG = {
    "tools": [
        {
            "toolSpec": {
                "name": "query_database",
                "description": "Execute a SELECT SQL query on the SQLite database containing historical costs, SLA targets, daily performance metrics, and incident records. Use this ONLY for historical queries. Tables and schemas: \n- monthly_costs: Columns: service (TEXT), month (TEXT in format 'YYYY-MM', e.g. '2026-03'), compute_cost (REAL), storage_cost (REAL), network_cost (REAL), third_party_cost (REAL), total_cost (REAL)\n- incidents: Columns: incident_id (TEXT, e.g. 'INC-001'), service (TEXT), date (TEXT in format 'YYYY-MM-DD'), severity (TEXT, e.g. 'P1'), duration_minutes (INTEGER), root_cause (TEXT), resolution (TEXT), team_responsible (TEXT), reported_by (TEXT)\n- sla_targets: Columns: service (TEXT), metric (TEXT, values: 'latency_p99_ms', 'error_rate_percent', 'requests_per_minute', 'availability_percent'), target (REAL), measurement_window (TEXT)\n- daily_metrics: Columns: date (TEXT in format 'YYYY-MM-DD'), service (TEXT), latency_p99_ms (REAL), error_rate_percent (REAL), requests_per_minute (INTEGER), availability_percent (REAL)",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "sql_query": {
                                "type": "string",
                                "description": "The SELECT SQL query to run. Example for total Q1 2026 costs: 'SELECT SUM(total_cost) FROM monthly_costs WHERE month IN (\\'2026-01\\', \\'2026-02\\', \\'2026-03\\')'"
                            }
                        },
                        "required": ["sql_query"]
                    }
                }
            }
        },
        {
            "toolSpec": {
                "name": "get_service_status",
                "description": "Get the current live operational status, active alerts, and 24h/7d/30d uptime percentages of a specific service from the monitoring API.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "service_name": {
                                "type": "string",
                                "description": "The exact name of the service: PaymentGW, OrderSvc, AuthSvc, NotificationSvc, ReportingSvc, or FraudDetector.",
                                "enum": ["PaymentGW", "OrderSvc", "AuthSvc", "NotificationSvc", "ReportingSvc", "FraudDetector"]
                            }
                        },
                        "required": ["service_name"]
                    }
                }
            }
        },
        {
            "toolSpec": {
                "name": "get_service_metrics",
                "description": "Get the current live performance metrics (latency p50/p95/p99, error rate, CPU utilization, memory utilization, and request volume) of a specific service from the monitoring API.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "service_name": {
                                "type": "string",
                                "description": "The exact name of the service: PaymentGW, OrderSvc, AuthSvc, NotificationSvc, ReportingSvc, or FraudDetector.",
                                "enum": ["PaymentGW", "OrderSvc", "AuthSvc", "NotificationSvc", "ReportingSvc", "FraudDetector"]
                            }
                        },
                        "required": ["service_name"]
                    }
                }
            }
        },
        {
            "toolSpec": {
                "name": "list_services",
                "description": "List all services monitored in the system.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {}
                    }
                }
            }
        },
        {
            "toolSpec": {
                "name": "get_incident_history",
                "description": "Get historical incident records (incidents list containing root causes, resolutions, severity, and durations) from the monitoring API. You can filter by service_name or retrieve all.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "service_name": {
                                "type": "string",
                                "description": "Optional name of the service to filter incidents.",
                                "enum": ["PaymentGW", "OrderSvc", "AuthSvc", "NotificationSvc", "ReportingSvc", "FraudDetector"]
                            }
                        }
                    }
                }
            }
        },
        {
            "toolSpec": {
                "name": "compare_services_metrics",
                "description": "Compare a specific performance metric across all services. Returns live values from all 6 services.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "metric_name": {
                                "type": "string",
                                "description": "The metric to compare: latency_p99_ms, error_rate_percent, requests_per_minute, cpu_utilization_percent, or memory_utilization_percent.",
                                "enum": ["latency_p99_ms", "error_rate_percent", "requests_per_minute", "cpu_utilization_percent", "memory_utilization_percent"]
                            }
                        },
                        "required": ["metric_name"]
                    }
                }
            }
        }
    ]
}

# ==========================================
# Core AI Chatbot Logic
# ==========================================

def _has_vietnamese(text: str) -> bool:
    """Detect if a string contains Vietnamese accented characters."""
    vietnamese_chars = re.compile(
        r'[àáảãạâầấẩẫậăằắẳẵặèéẻẽẹêềếểễệđìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ'
        r'ÀÁẢÃẠÂẦẤẨẪẬĂẰẮẲẴẶÈÉẺẼẸÊỀẾỂỄỆĐÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ]',
        re.UNICODE
    )
    return bool(vietnamese_chars.search(text))

def _translate_to_english(query: str) -> str:
    """Translate a Vietnamese search query to English using Bedrock."""
    prompt = (
        f"Translate the following Vietnamese search query to English for a search engine. "
        f"Output ONLY the English translation, no explanation, no quotes, no conversational filler:\n\n{query}"
    )
    try:
        response = bedrock.converse(
            modelId=MODEL_ID,
            messages=[{"role": "user", "content": [{"text": prompt}]}]
        )
        translated = response["output"]["message"]["content"][0]["text"].strip()
        if (translated.startswith('"') and translated.endswith('"')) or (translated.startswith("'") and translated.endswith("'")):
            translated = translated[1:-1].strip()
        print(f"-> [Translate] Translated query '{query}' to '{translated}'", flush=True)
        return translated
    except Exception as e:
        print(f"[Warning] Translation to English failed: {e}")
        return query

def retrieve_kb_chunks_raw(query, k=5):
    """Retrieve raw chunks from Bedrock Knowledge Base using agent runtime client."""
    try:
        response = kb.retrieve(
            knowledgeBaseId=KB_ID,
            retrievalQuery={"text": query},
            retrievalConfiguration={
                "vectorSearchConfiguration": {
                    "numberOfResults": k
                }
            }
        )
        return response.get("retrievalResults", [])
    except Exception as e:
        print(f"[Warning] Raw KB retrieval failed for '{query}': {e}")
        return []

def _is_multi_source_query(query: str) -> bool:
    """Detect queries needing multi-source retrieval (conflict resolution, etc.)."""
    q = query.lower()
    conflict  = ["rate limit", "version", "vs ", "changed", "difference", "old", "deprecated", "archived"]
    cross_doc = ["can they deploy", "approval", "who is responsible", "which team", "cause",
                 "why did", "compare", "policy", "procedure"]
    return any(p in q for p in conflict + cross_doc)

def _expand_query(query: str) -> list:
    """Generate 2 search variations for multi-source queries."""
    prompt = (
        f"Given: '{query}', write 2 alternative search queries with different keywords, same intent. "
        f"Output only 2 lines, one query per line. Do not write any other explanation or intro."
    )
    try:
        response = bedrock.converse(
            modelId=MODEL_ID,
            messages=[{"role": "user", "content": [{"text": prompt}]}]
        )
        text = response["output"]["message"]["content"][0]["text"].strip()
        variations = [v.strip() for v in text.split("\n") if v.strip()]
        return [query] + variations[:2]
    except Exception as e:
        print(f"[Warning] Query expansion failed: {e}")
        return [query]

def _hyde_query(query: str) -> str:
    """HyDE: generate a hypothetical answer document to improve retrieval."""
    prompt = (
        f"Write a short technical paragraph (2-3 sentences) that would be the ideal answer to: '{query}'. "
        f"Use specific technical terms and names as if from an internal company document. "
        f"Output only the paragraph, no preamble."
    )
    try:
        response = bedrock.converse(
            modelId=MODEL_ID,
            messages=[{"role": "user", "content": [{"text": prompt}]}]
        )
        return response["output"]["message"]["content"][0]["text"].strip()
    except Exception:
        return query

def _step_back_query(query: str) -> str:
    """Step-back prompting: generate a broader background query."""
    prompt = (
        f"Given the specific question: '{query}'\n"
        f"Generate ONE broader, more general question that provides useful background context. "
        f"Output only the question, nothing else."
    )
    try:
        response = bedrock.converse(
            modelId=MODEL_ID,
            messages=[{"role": "user", "content": [{"text": prompt}]}]
        )
        return response["output"]["message"]["content"][0]["text"].strip()
    except Exception:
        return query

def _rrf_merge(results_list: list, k: int = 60) -> list:
    """Reciprocal Rank Fusion — merge multiple ranked lists, deduplicate."""
    scores = {}
    items = {}
    for results in results_list:
        for rank, chunk in enumerate(results):
            # Unique identifier for chunk deduplication
            uri = chunk.get("location", {}).get("s3Location", {}).get("uri", "")
            text = chunk.get("content", {}).get("text", "")
            key = uri + "|" + text[:100]
            scores[key] = scores.get(key, 0) + 1.0 / (k + rank + 1)
            items[key] = chunk
    # Sort descending by RRF score
    sorted_keys = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)
    return [items[key] for key in sorted_keys]

def retrieve_kb_chunks(query, k=5):
    """Retrieve matching document chunks from Bedrock Knowledge Base using advanced logic."""
    search_query = query
    if _has_vietnamese(query):
        search_query = _translate_to_english(query)
        
    is_multi = _is_multi_source_query(search_query)
    
    if is_multi:
        print(f"-> [Advanced RAG] Multi-source query detected for '{search_query}'. Invoking expansion variations...", flush=True)
        queries = _expand_query(search_query)
        hyde_doc = _hyde_query(search_query)
        if hyde_doc != search_query:
            queries.append(hyde_doc)
        step_back = _step_back_query(search_query)
        if step_back and step_back != search_query:
            queries.append(step_back)
        
        # Deduplicate query variations
        unique_queries = list(dict.fromkeys(queries))
        
        all_results = []
        for q in unique_queries:
            all_results.append(retrieve_kb_chunks_raw(q, k=k))
        
        chunks = _rrf_merge(all_results)[:k]
    else:
        chunks = retrieve_kb_chunks_raw(search_query, k=k)
        
    # Archived docs sink to bottom (False < True, so False comes first)
    chunks.sort(key=lambda c: (
        "archived" in c.get("location", {}).get("s3Location", {}).get("uri", "").lower(), 
        -float(c.get("score", 0) or 0)
    ))
    
    # Adaptive retry: if we got fewer than 2 chunks, retry with step-back query
    if len(chunks) < 2:
        print("-> [Advanced RAG] Too few chunks. Retrying with step-back query...", flush=True)
        fallback_q = _step_back_query(search_query)
        chunks = retrieve_kb_chunks_raw(fallback_q, k=k)
        chunks.sort(key=lambda c: (
            "archived" in c.get("location", {}).get("s3Location", {}).get("uri", "").lower(), 
            -float(c.get("score", 0) or 0)
        ))
        
    return chunks

def rewrite_query_if_needed(chat_history, current_query):
    """Rewrite follow-up queries using LLM to make them self-contained (for RAG)."""
    if not chat_history:
        return current_query

    # Format chat history for rewriting prompt
    history_str = ""
    for msg in chat_history:
        role = msg["role"]
        text = ""
        if "content" in msg:
            for item in msg["content"]:
                if "text" in item:
                    text += item["text"]
        history_str += f"{role.upper()}: {text}\n"

    prompt = f"""You are a query rewriting assistant. Given a conversation history and a follow-up user query, analyze if the follow-up query depends on previous turns (e.g. contains pronouns like "it", "its", "their", "that service", "that incident", "the same issue" or refers to context established earlier).
If it is dependent, rewrite the follow-up query to be a self-contained, descriptive search query in the same language (English or Vietnamese) as the follow-up query.
If it is already self-contained or does not depend on history, output the original follow-up query exactly as is.

Do not add any explanations, introductory text, or markdown code blocks. Output ONLY the raw rewritten or original query.

Conversation History:
{history_str}

Follow-up User Query:
{current_query}

Self-contained Query:"""

    try:
        response = bedrock.converse(
            modelId=MODEL_ID,
            messages=[
                {
                    "role": "user",
                    "content": [{"text": prompt}]
                }
            ]
        )
        rewritten = response["output"]["message"]["content"][0]["text"].strip()
        # Clean quotes
        if (rewritten.startswith('"') and rewritten.endswith('"')) or (rewritten.startswith("'") and rewritten.endswith("'")):
            rewritten = rewritten[1:-1].strip()
        return rewritten
    except Exception as e:
        print(f"[Warning] Query rewriting failed: {e}. Using original query.")
        return current_query

def ask_chatbot(user_query, conversation_history, model_id=MODEL_ID, k=5):
    """
    Core function that handles:
    1. Query rewriting (Memory resolution)
    2. Knowledge Base Retrieval (Advanced RAG)
    3. Tool use invocation loop (Converse API)
    """
    print(f"\n{'='*60}", flush=True)
    print(f"[Chat] Received question: {user_query[:80]}{'...' if len(user_query) > 80 else ''}", flush=True)
    print(f"{'='*60}", flush=True)

    reasoning_logs = []

    # 1. Memory / Query Rewriting
    print("[Step 1/3] Rewriting query if needed...", flush=True)
    rewritten_query = rewrite_query_if_needed(conversation_history, user_query)
    if rewritten_query != user_query:
        print(f"-> [Memory] Rewritten query: '{rewritten_query}'", flush=True)

    # 2. Translate if Vietnamese
    is_vi = _has_vietnamese(rewritten_query)
    translated_query = rewritten_query
    if is_vi:
        translated_query = _translate_to_english(rewritten_query)
        reasoning_logs.append({
            "tool": "Translation (VI -> EN)",
            "args": {
                "original_vietnamese_query": user_query,
                "rewritten_vietnamese_query": rewritten_query,
                "english_search_query": translated_query
            }
        })
    elif rewritten_query != user_query:
        reasoning_logs.append({
            "tool": "Query Rewriter (Memory)",
            "args": {
                "original_query": user_query,
                "rewritten_query": rewritten_query
            }
        })

    # 3. Knowledge Base RAG Retrieval
    print("[Step 2/3] Retrieving from Knowledge Base (RAG)...", flush=True)
    chunks = retrieve_kb_chunks(translated_query, k=k)
    context_parts = []
    sources = []
    for c in chunks:
        context_parts.append(c["content"]["text"])
        uri = c["location"]["s3Location"]["uri"]
        filename = uri.split("/")[-1]
        if filename not in sources:
            sources.append(filename)

    context = "\n---\n".join(context_parts)
    print(f"[Step 2/3] Found {len(chunks)} chunks from {len(sources)} source(s): {sources}", flush=True)
    
    # Add RAG log
    reasoning_logs.append({
        "tool": "RAG Retrieval",
        "args": {
            "search_query": translated_query,
            "retrieved_chunks": len(chunks),
            "source_documents": sources
        }
    })
    print("[Step 3/3] Calling Bedrock LLM (this may take 5-15s)...", flush=True)

    # 3. Formulate System Prompt
    system_prompt = f"""You are a bilingual company internal assistant for GeekBrain, a fintech startup.
Your job is to answer the user's questions accurately and professionally.

LANGUAGE RULE (HIGHEST PRIORITY — follow this above all else):
- Detect the language of the user's CURRENT question.
- If the user writes in Vietnamese, you MUST respond ENTIRELY in Vietnamese with full diacritics.
- If the user writes in English, you MUST respond ENTIRELY in English.
- The Knowledge Base documents are in English. Read them and translate/summarize the answer in Vietnamese when responding to a Vietnamese query.
- Never mix languages in a single response.
- Nếu người dùng hỏi bằng tiếng Việt, bạn PHẢI trả lời bằng tiếng Việt tự nhiên, chuẩn văn phong công sở và có đầy đủ dấu.

You have access to a Knowledge Base of company documents (provided in the context below) and a set of tools to query historical databases or check live system metrics and operational status.

GUIDELINES:
1. Answer ONLY using the provided Context and the results of any Tool Calls you execute. Do not assume or hallucinate.
2. If the information is not found in either the Context or the Tool results:
   - If asked in Vietnamese: respond with "Không tìm thấy thông tin này trong Knowledge Base."
   - If asked in English: respond with "This information was not found in the Knowledge Base."
3. CITATION: Always include the source document names (e.g., [api_reference_v2.md], [team_platform.md]) or database/monitoring system in your answer.
4. CONFLICT RESOLUTION: When multiple documents provide different or conflicting information, check their file names, dates, or version numbers. Prefer the most recent/active version (e.g., trust api_reference_v2.md over api_reference_v1_archived.md). Explicitly state the conflict and why you trust the chosen version.
5. NUMERICAL ACCURACY: When using tool results (e.g. SQLite database queries or live metrics), ensure exact numbers are used (e.g., $16,500, p99 latency 185ms). Never round off or alter numerical results.
6. DATA LAYER IDENTIFICATION & TOOL LOGIC:
   - The database ONLY contains 4 tables: 'monthly_costs', 'incidents', 'sla_targets', and 'daily_metrics'.
   - Do NOT attempt to query the database for document names, policies, handbooks, or guides (e.g., 'deployment_policy', 'On-Call Handbook'). Those do not exist as tables in the database.
   - All guides, handbooks, reviews, policies, and postmortems are in the RAG Context (provided below). Read the Context directly to answer questions about policies, processes, team lead names, and incident postmortems.
   - For questions comparing live status/metrics with historical stats or SLA targets (e.g. "Is NotificationSvc currently meeting its SLA targets?" or "Compare PaymentGW's current latency to its Q1 average"), you MUST call BOTH 'get_service_metrics' (to get live metrics) and 'query_database' (to query 'sla_targets' or 'daily_metrics' table in the database).
   - Q1 2026 corresponds to months '2026-01', '2026-02', and '2026-03' in the SQLite tables. You cannot query a column 'quarter'; you must use 'month' or 'date' clauses.
7. RESPONSE COMPLETENESS: Always output a final user-facing text response. Do not output only thinking blocks or empty answers. If the information is available in the context or database tool results, formulate a complete answer.
8. MATHEMATICAL COMPARISONS: When comparing live metric values against SLA targets, perform the comparison accurately. For example, a live error rate of 2.07% is LARGER than a target of 1.0% (meaning it violates/exceeds/breaches the target). A latency of 3118ms is LARGER than a target of 2000ms (breaching the target). Double-check your logic for larger-than vs smaller-than.

Context from Knowledge Base:
{context}
"""

    # 4. Initiate Bedrock Converse Loop
    current_messages = list(conversation_history)
    current_messages.append({
        "role": "user",
        "content": [{"text": user_query}]
    })

    max_turns = 5  # Reduced from 10 to avoid long waits on complex queries

    for turn in range(max_turns):
        try:
            response = bedrock.converse(
                modelId=model_id,
                messages=current_messages,
                system=[{"text": system_prompt}],
                toolConfig=TOOL_CONFIG
            )
        except Exception as e:
            error_msg = f"Bedrock converse invocation failed: {e}"
            print(f"[Error] {error_msg}")
            return error_msg, conversation_history, reasoning_logs

        output_message = response["output"]["message"]
        current_messages.append(output_message)

        # Check if model wants to call tools
        tool_requests = [c["toolUse"] for c in output_message.get("content", []) if "toolUse" in c]

        if not tool_requests:
            # Final text response reached
            text_response = ""
            for content_item in output_message.get("content", []):
                if "text" in content_item:
                    text_response += content_item["text"]

            # Strip <thinking>...</thinking> blocks
            text_response = re.sub(r"<thinking>.*?</thinking>", "", text_response, flags=re.DOTALL).strip()

            # If still empty after stripping, return a helpful fallback
            if not text_response:
                text_response = "Xin lỗi, mô hình không tạo được câu trả lời. Vui lòng thử lại."

            print(f"[Done] Response ready ({len(text_response)} chars). Logs collected: {len(reasoning_logs)} items", flush=True)

            return text_response, current_messages, reasoning_logs

        # Execute tool calls
        tool_results = []
        for tool_req in tool_requests:
            tool_name = tool_req["name"]
            tool_use_id = tool_req["toolUseId"]
            tool_args = tool_req["input"]

            # Log the tool call
            reasoning_logs.append({"tool": tool_name, "args": tool_args})
            print(f"-> [Tool Call] Executing '{tool_name}' with arguments: {tool_args}", flush=True)

            try:
                result = execute_tool(tool_name, tool_args)
                # Bedrock converse API requires tool output json to be a dict (object) not list (array)
                if isinstance(result, list):
                    result = {"data": result}
                status = "success"
            except Exception as e:
                result = {"error": str(e)}
                status = "error"
                print(f"-> [Tool Error] Tool '{tool_name}' failed: {e}", flush=True)

            tool_results.append({
                "toolResult": {
                    "toolUseId": tool_use_id,
                    "status": status,
                    "content": [{"json": result}]
                }
            })

        # Send tool results back to LLM
        current_messages.append({
            "role": "user",
            "content": tool_results
        })

    return "Reached maximum tool execution turns.", current_messages, reasoning_logs

# ==========================================
# CLI Interface
# ==========================================

def run_cli():
    print("====================================================")
    print("      GEEKBRAIN INTERNAL AI CHATBOT (L1 - L4)       ")
    print("====================================================")
    print(f"Model ID: {MODEL_ID}")
    print(f"KB ID:    {KB_ID}")
    print(f"DB Path:  {DB_PATH}")
    print(f"API URL:  {API_URL}")
    print("----------------------------------------------------")
    print("Type 'exit' to quit. Type 'clear' to reset memory.")
    print("====================================================\n")

    history = []
    while True:
        try:
            user_input = input("\nYou: ")
        except (KeyboardInterrupt, EOFError):
            print("\nExiting. Goodbye!")
            break

        if not user_input.strip():
            continue

        if user_input.lower() == "exit":
            print("Goodbye!")
            break

        if user_input.lower() == "clear":
            history = []
            print("[System] Chat memory cleared.")
            continue

        # Execute query
        print("\nThinking...")
        answer, history, logs = ask_chatbot(user_input, history)
        
        print("\nAssistant:")
        print(answer)

if __name__ == "__main__":
    run_cli()
