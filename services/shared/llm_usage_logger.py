"""
LLM Usage Logger - Tracks token consumption per model and agent
Stores data in PostgreSQL for analytics and billing
Exposes metrics to Prometheus for real-time monitoring
"""

import logging
import os
from datetime import datetime
from typing import Optional, Dict, Any
from decimal import Decimal

import asyncpg
import psycopg2
from psycopg2.extras import execute_values

# Prometheus metrics
try:
    from prometheus_client import Counter, Histogram, Gauge
    
    # Counter: Total tokens consumed
    tokens_total = Counter(
        'llm_tokens_total',
        'Total LLM tokens consumed',
        ['model', 'agent', 'provider', 'token_type']
    )
    
    # Histogram: Response time distribution
    request_duration_seconds = Histogram(
        'llm_request_duration_seconds',
        'LLM request duration in seconds',
        ['model', 'agent', 'provider'],
        buckets=(0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0)
    )
    
    # Gauge: Cost accumulation
    cost_total = Gauge(
        'llm_cost_total',
        'Total LLM cost in USD',
        ['model', 'agent', 'provider']
    )
    
    # Counter: Request count
    requests_total = Counter(
        'llm_requests_total',
        'Total LLM requests',
        ['model', 'agent', 'provider', 'status']
    )
    
    PROMETHEUS_ENABLED = True
except ImportError:
    PROMETHEUS_ENABLED = False
    logger.warning("Prometheus client not available, metrics disabled")

logger = logging.getLogger(__name__)

# Model pricing (USD per 1K tokens)
MODEL_PRICING = {
    "gemini-2.5-flash": {"input": 0.000075, "output": 0.0003},
    "gemini-2.0-flash": {"input": 0.000075, "output": 0.0003},
    "deepseek-chat": {"input": 0.0014, "output": 0.0042},
    "deepseek-coder": {"input": 0.0014, "output": 0.0042},
    "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
    "gpt-4o": {"input": 0.005, "output": 0.015},
    "llama-3.1-8b-instant": {"input": 0.05, "output": 0.1},
    "claude-3.5-sonnet": {"input": 0.003, "output": 0.015},
    "claude-3-sonnet": {"input": 0.003, "output": 0.015},
}


def calculate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> Dict[str, float]:
    """
    Calculate input, output and total cost for a request.
    
    Args:
        model: Model name
        prompt_tokens: Number of prompt tokens
        completion_tokens: Number of completion tokens
    
    Returns:
        Dict with input_cost, output_cost, total_cost (in USD)
    """
    if model not in MODEL_PRICING:
        logger.warning(f"Unknown model {model}, cost will be 0")
        return {"input_cost": 0.0, "output_cost": 0.0, "total_cost": 0.0}
    
    pricing = MODEL_PRICING[model]
    input_cost = (prompt_tokens / 1000) * pricing["input"]
    output_cost = (completion_tokens / 1000) * pricing["output"]
    total_cost = input_cost + output_cost
    
    return {
        "input_cost": round(input_cost, 6),
        "output_cost": round(output_cost, 6),
        "total_cost": round(total_cost, 6)
    }


def get_db_connection():
    """Get PostgreSQL connection from environment."""
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=int(os.getenv("POSTGRES_HOST_PORT", 5432)),
        database=os.getenv("POSTGRES_DB", "ai_factory"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD", "password")
    )


def log_llm_usage(
    agent_name: str,
    model_name: str,
    provider: str,
    prompt_tokens: int,
    completion_tokens: int,
    response_time_ms: Optional[int] = None,
    project_id: Optional[str] = None,
    workspace_id: Optional[str] = None,
    request_id: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens_requested: Optional[int] = None,
    user_id: Optional[str] = None,
    ip_address: Optional[str] = None
) -> Dict[str, Any]:
    """
    Log LLM usage to PostgreSQL.
    
    Args:
        agent_name: Name of the agent (architect, developer, owner, etc)
        model_name: Name of the model used
        provider: Provider (google, deepseek, openai, groq)
        prompt_tokens: Number of input tokens
        completion_tokens: Number of output tokens
        response_time_ms: Response time in milliseconds
        project_id: Project ID for tracking
        workspace_id: Workspace ID for tracking
        request_id: Request ID for correlation
        temperature: Temperature used in the request
        max_tokens_requested: Max tokens requested
        user_id: User ID for auditing
        ip_address: IP address of the caller
    
    Returns:
        Dict with saved record details
    """
    total_tokens = prompt_tokens + completion_tokens
    costs = calculate_cost(model_name, prompt_tokens, completion_tokens)
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Insert log
        query = """
            INSERT INTO llm_usage_logs (
                created_at, project_id, workspace_id, agent_name, request_id,
                model_name, provider, prompt_tokens, completion_tokens, total_tokens,
                input_cost, output_cost, total_cost, response_time_ms, temperature,
                max_tokens_requested, user_id, ip_address
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
            RETURNING id, created_at;
        """
        
        cursor.execute(query, (
            datetime.utcnow(),
            project_id,
            workspace_id,
            agent_name,
            request_id,
            model_name,
            provider,
            prompt_tokens,
            completion_tokens,
            total_tokens,
            costs["input_cost"],
            costs["output_cost"],
            costs["total_cost"],
            response_time_ms,
            temperature,
            max_tokens_requested,
            user_id,
            ip_address
        ))
        
        result = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()
        
        log_entry = {
            "id": result[0],
            "agent": agent_name,
            "model": model_name,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "cost_usd": costs["total_cost"]
        }
        
        # Record Prometheus metrics
        if PROMETHEUS_ENABLED:
            try:
                tokens_total.labels(
                    model=model_name,
                    agent=agent_name,
                    provider=provider,
                    token_type='prompt'
                ).inc(prompt_tokens)
                
                tokens_total.labels(
                    model=model_name,
                    agent=agent_name,
                    provider=provider,
                    token_type='completion'
                ).inc(completion_tokens)
                
                if response_time_ms:
                    request_duration_seconds.labels(
                        model=model_name,
                        agent=agent_name,
                        provider=provider
                    ).observe(response_time_ms / 1000.0)
                
                cost_total.labels(
                    model=model_name,
                    agent=agent_name,
                    provider=provider
                ).inc(costs["total_cost"])
                
                requests_total.labels(
                    model=model_name,
                    agent=agent_name,
                    provider=provider,
                    status='success'
                ).inc()
            except Exception as e:
                logger.warning(f"Failed to record Prometheus metrics: {e}")
        
        logger.info(
            f"LLM_USAGE | agent={agent_name} | model={model_name} | "
            f"prompt={prompt_tokens} | completion={completion_tokens} | "
            f"total={total_tokens} | cost=${costs['total_cost']:.6f}"
        )
        
        return log_entry
        
    except Exception as e:
        logger.error(f"Failed to log LLM usage: {e}")
        return {}


async def log_llm_usage_async(
    agent_name: str,
    model_name: str,
    provider: str,
    prompt_tokens: int,
    completion_tokens: int,
    response_time_ms: Optional[int] = None,
    project_id: Optional[str] = None,
    workspace_id: Optional[str] = None,
    request_id: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens_requested: Optional[int] = None,
    user_id: Optional[str] = None,
    ip_address: Optional[str] = None
) -> Dict[str, Any]:
    """Async version of log_llm_usage (for async handlers)."""
    total_tokens = prompt_tokens + completion_tokens
    costs = calculate_cost(model_name, prompt_tokens, completion_tokens)
    
    try:
        conn = await asyncpg.connect(
            host=os.getenv("POSTGRES_HOST", "postgres"),
            port=int(os.getenv("POSTGRES_HOST_PORT", 5432)),
            database=os.getenv("POSTGRES_DB", "ai_factory"),
            user=os.getenv("POSTGRES_USER", "postgres"),
            password=os.getenv("POSTGRES_PASSWORD", "password")
        )
        
        query = """
            INSERT INTO llm_usage_logs (
                created_at, project_id, workspace_id, agent_name, request_id,
                model_name, provider, prompt_tokens, completion_tokens, total_tokens,
                input_cost, output_cost, total_cost, response_time_ms, temperature,
                max_tokens_requested, user_id, ip_address
            ) VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18
            )
            RETURNING id, created_at;
        """
        
        result = await conn.fetchrow(query,
            datetime.utcnow(),
            project_id,
            workspace_id,
            agent_name,
            request_id,
            model_name,
            provider,
            prompt_tokens,
            completion_tokens,
            total_tokens,
            Decimal(str(costs["input_cost"])),
            Decimal(str(costs["output_cost"])),
            Decimal(str(costs["total_cost"])),
            response_time_ms,
            temperature,
            max_tokens_requested,
            user_id,
            ip_address
        )
        
        await conn.close()
        
        log_entry = {
            "id": result["id"],
            "agent": agent_name,
            "model": model_name,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "cost_usd": float(costs["total_cost"])
        }
        
        # Record Prometheus metrics
        if PROMETHEUS_ENABLED:
            try:
                tokens_total.labels(
                    model=model_name,
                    agent=agent_name,
                    provider=provider,
                    token_type='prompt'
                ).inc(prompt_tokens)
                
                tokens_total.labels(
                    model=model_name,
                    agent=agent_name,
                    provider=provider,
                    token_type='completion'
                ).inc(completion_tokens)
                
                if response_time_ms:
                    request_duration_seconds.labels(
                        model=model_name,
                        agent=agent_name,
                        provider=provider
                    ).observe(response_time_ms / 1000.0)
                
                cost_total.labels(
                    model=model_name,
                    agent=agent_name,
                    provider=provider
                ).inc(costs["total_cost"])
                
                requests_total.labels(
                    model=model_name,
                    agent=agent_name,
                    provider=provider,
                    status='success'
                ).inc()
            except Exception as e:
                logger.warning(f"Failed to record Prometheus metrics: {e}")
        
        logger.info(
            f"LLM_USAGE | agent={agent_name} | model={model_name} | "
            f"prompt={prompt_tokens} | completion={completion_tokens} | "
            f"total={total_tokens} | cost=${costs['total_cost']:.6f}"
        )
        
        return log_entry
        
    except Exception as e:
        logger.error(f"Failed to log LLM usage (async): {e}")
        return {}


def get_token_usage_by_model(days: int = 7) -> Dict[str, Any]:
    """Get token usage summary grouped by model."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        query = """
            SELECT 
                model_name,
                provider,
                agent_name,
                COUNT(*) as request_count,
                SUM(prompt_tokens) as total_prompt_tokens,
                SUM(completion_tokens) as total_completion_tokens,
                SUM(total_tokens) as total_tokens,
                ROUND(AVG(total_tokens)::NUMERIC, 2) as avg_tokens_per_request,
                ROUND(SUM(total_cost)::NUMERIC, 4) as total_cost
            FROM llm_usage_logs
            WHERE created_at > NOW() - INTERVAL '%s days'
            GROUP BY model_name, provider, agent_name
            ORDER BY total_tokens DESC;
        """ % days
        
        cursor.execute(query)
        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return {
            "columns": columns,
            "data": rows
        }
    except Exception as e:
        logger.error(f"Failed to get token usage: {e}")
        return {}


def get_token_usage_by_agent(days: int = 7) -> Dict[str, Any]:
    """Get token usage summary grouped by agent."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        query = """
            SELECT 
                agent_name,
                COUNT(*) as request_count,
                SUM(prompt_tokens) as total_prompt_tokens,
                SUM(completion_tokens) as total_completion_tokens,
                SUM(total_tokens) as total_tokens,
                ROUND(AVG(total_tokens)::NUMERIC, 2) as avg_tokens_per_request,
                ROUND(SUM(total_cost)::NUMERIC, 4) as total_cost
            FROM llm_usage_logs
            WHERE created_at > NOW() - INTERVAL '%s days'
            GROUP BY agent_name
            ORDER BY total_tokens DESC;
        """ % days
        
        cursor.execute(query)
        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return {
            "columns": columns,
            "data": rows
        }
    except Exception as e:
        logger.error(f"Failed to get token usage by agent: {e}")
        return {}
