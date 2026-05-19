"""User database operations."""

import os
from typing import Optional, List, Dict, Any
import psycopg2
from psycopg2.extras import RealDictCursor

# Database connection
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:password@postgres:5432/ai_factory"
)


def get_db_connection():
    """Get database connection."""
    return psycopg2.connect(DATABASE_URL)


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    """Get user by email with their roles."""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT 
                    u.id,
                    u.email,
                    u.hashed_password,
                    u.full_name,
                    u.is_active,
                    u.created_at,
                    COALESCE(
                        json_agg(
                            json_build_object(
                                'id', r.id,
                                'name', r.name,
                                'description', r.description
                            )
                        ) FILTER (WHERE r.id IS NOT NULL),
                        '[]'::json
                    ) as roles
                FROM users u
                LEFT JOIN user_roles ur ON u.id = ur.user_id
                LEFT JOIN roles r ON ur.role_id = r.id
                WHERE u.email = %s
                GROUP BY u.id, u.email, u.hashed_password, u.full_name, u.is_active, u.created_at
            """, (email,))
            
            result = cur.fetchone()
            return dict(result) if result else None


def get_user_by_id(user_id: str) -> Optional[Dict[str, Any]]:
    """Get user by ID with their roles."""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT 
                    u.id,
                    u.email,
                    u.full_name,
                    u.is_active,
                    u.created_at,
                    COALESCE(
                        json_agg(
                            json_build_object(
                                'id', r.id,
                                'name', r.name,
                                'description', r.description
                            )
                        ) FILTER (WHERE r.id IS NOT NULL),
                        '[]'::json
                    ) as roles
                FROM users u
                LEFT JOIN user_roles ur ON u.id = ur.user_id
                LEFT JOIN roles r ON ur.role_id = r.id
                WHERE u.id::text = %s
                GROUP BY u.id, u.email, u.full_name, u.is_active, u.created_at
            """, (user_id,))
            
            result = cur.fetchone()
            return dict(result) if result else None


def create_user(email: str, hashed_password: str, full_name: Optional[str] = None) -> Dict[str, Any]:
    """Create a new user."""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                INSERT INTO users (email, hashed_password, full_name)
                VALUES (%s, %s, %s)
                RETURNING id, email, full_name, is_active, created_at
            """, (email, hashed_password, full_name))
            
            conn.commit()
            result = cur.fetchone()
            return dict(result)


def assign_role_to_user(user_id: str, role_name: str) -> bool:
    """Assign a role to a user."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO user_roles (user_id, role_id)
                SELECT %s::uuid, r.id FROM roles r WHERE r.name = %s
                ON CONFLICT DO NOTHING
            """, (user_id, role_name))
            
            conn.commit()
            return True


def list_users(limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
    """List all users with their roles."""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT 
                    u.id,
                    u.email,
                    u.full_name,
                    u.is_active,
                    u.created_at,
                    COALESCE(
                        json_agg(
                            json_build_object(
                                'id', r.id,
                                'name', r.name
                            )
                        ) FILTER (WHERE r.id IS NOT NULL),
                        '[]'::json
                    ) as roles
                FROM users u
                LEFT JOIN user_roles ur ON u.id = ur.user_id
                LEFT JOIN roles r ON ur.role_id = r.id
                GROUP BY u.id, u.email, u.full_name, u.is_active, u.created_at
                ORDER BY u.created_at DESC
                LIMIT %s OFFSET %s
            """, (limit, offset))
            
            results = cur.fetchall()
            return [dict(row) for row in results]


def list_roles() -> List[Dict[str, Any]]:
    """List all roles."""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT id, name, description, created_at
                FROM roles
                ORDER BY name
            """)
            
            results = cur.fetchall()
            return [dict(row) for row in results]

