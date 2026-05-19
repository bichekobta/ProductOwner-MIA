#!/usr/bin/env python3
"""
Script para consultar y mostrar el consumo de tokens por modelo y agente
Ejecutar: python3 scripts/token_usage_report.py
"""

import os
import sys
from datetime import datetime
from pathlib import Path
import json

# Agregar services/shared al path
sys.path.insert(0, str(Path(__file__).parent.parent / "services" / "shared"))

try:
    import psycopg2
except ImportError:
    print("Instalando dependencias...")
    os.system("pip install psycopg2-binary -q")
    import psycopg2

def get_db_connection():
    """Get PostgreSQL connection."""
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=int(os.getenv("POSTGRES_HOST_PORT", 5432)),
        database=os.getenv("POSTGRES_DB", "ai_factory"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD", "password")
    )


def print_table(headers, data):
    """Simple table printer without tabulate."""
    # Calculate column widths
    col_widths = [len(h) for h in headers]
    for row in data:
        for i, cell in enumerate(row):
            col_widths[i] = max(col_widths[i], len(str(cell)))
    
    # Print header
    header_row = " | ".join(f"{h:<{col_widths[i]}}" for i, h in enumerate(headers))
    print(header_row)
    print("-" * len(header_row))
    
    # Print rows
    for row in data:
        row_str = " | ".join(f"{str(cell):<{col_widths[i]}}" for i, cell in enumerate(row))
        print(row_str)


def get_usage_by_model(days=7):
    """Get token usage by model."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        query = """
            SELECT 
                model_name,
                provider,
                agent_name,
                COUNT(*) as requests,
                SUM(prompt_tokens) as prompt_tokens,
                SUM(completion_tokens) as completion_tokens,
                SUM(total_tokens) as total_tokens,
                ROUND(AVG(total_tokens)::NUMERIC, 0)::INT as avg_tokens,
                ROUND(SUM(total_cost)::NUMERIC, 4) as total_cost
            FROM llm_usage_logs
            WHERE created_at > NOW() - INTERVAL '%s days'
            GROUP BY model_name, provider, agent_name
            ORDER BY total_tokens DESC;
        """ % days
        
        cursor.execute(query)
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        
        if not rows:
            print("❌ No hay datos de uso de tokens en los últimos {} días".format(days))
            return
        
        print("\n" + "═" * 100)
        print(f"  📊 CONSUMO DE TOKENS POR MODELO (Últimos {days} días)")
        print("═" * 100 + "\n")
        
        headers = ["Modelo", "Provider", "Agente", "Requests", "Prompt", "Completion", "Total", "Promedio", "Costo USD"]
        table_data = []
        
        for row in rows:
            model, provider, agent, requests, prompt_tokens, completion_tokens, total_tokens, avg_tokens, cost = row
            table_data.append([
                model or "-",
                provider or "-",
                agent or "-",
                f"{requests:,}",
                f"{prompt_tokens or 0:,}",
                f"{completion_tokens or 0:,}",
                f"{total_tokens or 0:,}",
                f"{avg_tokens or 0:,}",
                f"${cost:.4f}" if cost else "$0"
            ])
        
        print_table(headers, table_data)
        
        # Resumen total
        total_tokens = sum(row[6] if row[6] else 0 for row in rows)
        total_cost = sum(float(row[8]) if row[8] else 0 for row in rows)
        
        print(f"\n📈 RESUMEN TOTAL:")
        print(f"   • Total tokens consumidos: {total_tokens:,}")
        print(f"   • Costo total: ${total_cost:.4f}")
        print(f"   • Modelos diferentes: {len(set(row[0] for row in rows if row[0]))}")
        print(f"   • Agentes activos: {len(set(row[2] for row in rows if row[2]))}")
        
    except Exception as e:
        print(f"❌ Error: {e}")


def get_usage_by_agent(days=7):
    """Get token usage by agent."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        query = """
            SELECT 
                agent_name,
                COUNT(*) as requests,
                SUM(prompt_tokens) as prompt_tokens,
                SUM(completion_tokens) as completion_tokens,
                SUM(total_tokens) as total_tokens,
                ROUND(AVG(total_tokens)::NUMERIC, 0)::INT as avg_tokens,
                ROUND(SUM(total_cost)::NUMERIC, 4) as total_cost
            FROM llm_usage_logs
            WHERE created_at > NOW() - INTERVAL '%s days'
            GROUP BY agent_name
            ORDER BY total_tokens DESC;
        """ % days
        
        cursor.execute(query)
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        
        if not rows:
            print("❌ No hay datos disponibles")
            return
        
        print("\n" + "═" * 100)
        print(f"  🤖 CONSUMO DE TOKENS POR AGENTE (Últimos {days} días)")
        print("═" * 100 + "\n")
        
        headers = ["Agente", "Requests", "Prompt", "Completion", "Total", "Promedio", "Costo USD"]
        table_data = []
        
        for row in rows:
            agent, requests, prompt_tokens, completion_tokens, total_tokens, avg_tokens, cost = row
            table_data.append([
                agent or "unknown",
                f"{requests:,}",
                f"{prompt_tokens or 0:,}",
                f"{completion_tokens or 0:,}",
                f"{total_tokens or 0:,}",
                f"{avg_tokens or 0:,}",
                f"${cost:.4f}" if cost else "$0"
            ])
        
        print_table(headers, table_data)
        
    except Exception as e:
        print(f"❌ Error: {e}")


def get_hourly_usage(hours=24):
    """Get token usage by hour."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        query = """
            SELECT 
                DATE_TRUNC('hour', created_at) as hour,
                agent_name,
                model_name,
                COUNT(*) as requests,
                SUM(total_tokens) as total_tokens,
                ROUND(SUM(total_cost)::NUMERIC, 4) as total_cost
            FROM llm_usage_logs
            WHERE created_at > NOW() - INTERVAL '%s hours'
            GROUP BY DATE_TRUNC('hour', created_at), agent_name, model_name
            ORDER BY hour DESC
            LIMIT 24;
        """ % hours
        
        cursor.execute(query)
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        
        if not rows:
            print("❌ No hay datos disponibles")
            return
        
        print("\n" + "═" * 100)
        print(f"  📈 CONSUMO HORARIO (Últimas {hours} horas)")
        print("═" * 100 + "\n")
        
        headers = ["Hora (UTC)", "Agente", "Modelo", "Requests", "Tokens", "Costo USD"]
        table_data = []
        
        for row in rows:
            hour, agent, model, requests, tokens, cost = row
            hour_str = hour.strftime("%Y-%m-%d %H:%M") if hour else "N/A"
            table_data.append([
                hour_str,
                agent or "unknown",
                model or "-",
                f"{requests:,}",
                f"{tokens or 0:,}",
                f"${cost:.4f}" if cost else "$0"
            ])
        
        print_table(headers, table_data)
        
    except Exception as e:
        print(f"❌ Error: {e}")


def main():
    """Main function."""
    print("\n" + "=" * 80)
    print("  🎯 REPORTE DE CONSUMO DE TOKENS")
    print("=" * 80)
    
    # Verificar tabla existe
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*) FROM information_schema.tables 
            WHERE table_name='llm_usage_logs'
        """)
        exists = cursor.fetchone()[0] > 0
        cursor.close()
        conn.close()
        
        if not exists:
            print("\n❌ La tabla llm_usage_logs no existe en la base de datos")
            print("Ejecuta primero la creación de la tabla desde TOKEN_TRACKING_SOLUTION.md")
            sys.exit(1)
    except Exception as e:
        print(f"\n❌ No se puede conectar a la BD: {e}")
        sys.exit(1)
    
    # Mostrar reportes
    get_usage_by_model(days=7)
    get_usage_by_agent(days=7)
    get_hourly_usage(hours=24)
    
    print("\n" + "=" * 80)
    print(f"  Reporte generado: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
