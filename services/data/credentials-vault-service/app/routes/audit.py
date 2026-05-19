"""
Audit log endpoints.
"""

import logging
from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..database import get_db_session
from ..models import AccessLogResponse, AccessLogListResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/audit", tags=["audit"])


@router.get("/credentials/{credential_id}", response_model=AccessLogListResponse)
async def get_credential_access_logs(
    credential_id: UUID,
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of logs to return"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    start_date: Optional[datetime] = Query(None, description="Start date filter"),
    end_date: Optional[datetime] = Query(None, description="End date filter"),
    db: Session = Depends(get_db_session),
) -> AccessLogListResponse:
    """Get access logs for a specific credential."""
    try:
        conditions = ["credential_id = :credential_id"]
        params = {
            "credential_id": str(credential_id),
            "limit": limit,
            "offset": offset
        }
        
        if start_date:
            conditions.append("accessed_at >= :start_date")
            params["start_date"] = start_date
        
        if end_date:
            conditions.append("accessed_at <= :end_date")
            params["end_date"] = end_date
        
        where_clause = " AND ".join(conditions)
        
        # Query logs
        stmt = text(f"""
            SELECT id, credential_id, accessed_by, service_name, access_type,
                   ip_address, user_agent, request_id, accessed_at, success,
                   error_message, metadata
            FROM credential_access_logs
            WHERE {where_clause}
            ORDER BY accessed_at DESC
            LIMIT :limit OFFSET :offset
        """)
        
        result = db.execute(stmt, params)
        rows = result.mappings().all()
        
        # Count total
        count_stmt = text(f"""
            SELECT COUNT(*) as total
            FROM credential_access_logs
            WHERE {where_clause}
        """)
        count_result = db.execute(count_stmt, {k: v for k, v in params.items() if k not in ('limit', 'offset')})
        total = count_result.scalar()
        
        logs = []
        for row in rows:
            # Parse metadata JSON
            metadata = {}
            if row.get("metadata"):
                try:
                    import json
                    metadata = json.loads(row["metadata"]) if isinstance(row["metadata"], str) else row["metadata"]
                except Exception:
                    pass
            
            logs.append(AccessLogResponse(
                id=UUID(row["id"]),
                credential_id=UUID(row["credential_id"]),
                accessed_by=UUID(row["accessed_by"]) if row.get("accessed_by") else None,
                service_name=row.get("service_name"),
                access_type=row["access_type"],
                ip_address=str(row["ip_address"]) if row.get("ip_address") else None,
                user_agent=row.get("user_agent"),
                request_id=UUID(row["request_id"]) if row.get("request_id") else None,
                accessed_at=row["accessed_at"],
                success=row["success"],
                error_message=row.get("error_message"),
                metadata=metadata
            ))
        
        return AccessLogListResponse(logs=logs, total=total)
    
    except Exception as e:
        logger.error(f"Error getting access logs: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get access logs"
        )


@router.get("/access-logs", response_model=AccessLogListResponse)
async def list_access_logs(
    credential_id: Optional[UUID] = Query(None, description="Filter by credential ID"),
    service_name: Optional[str] = Query(None, description="Filter by service name"),
    access_type: Optional[str] = Query(None, description="Filter by access type"),
    success: Optional[bool] = Query(None, description="Filter by success status"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    db: Session = Depends(get_db_session),
) -> AccessLogListResponse:
    """List all access logs with optional filters."""
    try:
        conditions = []
        params = {
            "limit": limit,
            "offset": offset
        }
        
        if credential_id:
            conditions.append("credential_id = :credential_id")
            params["credential_id"] = str(credential_id)
        
        if service_name:
            conditions.append("service_name = :service_name")
            params["service_name"] = service_name
        
        if access_type:
            conditions.append("access_type = :access_type")
            params["access_type"] = access_type
        
        if success is not None:
            conditions.append("success = :success")
            params["success"] = success
        
        if start_date:
            conditions.append("accessed_at >= :start_date")
            params["start_date"] = start_date
        
        if end_date:
            conditions.append("accessed_at <= :end_date")
            params["end_date"] = end_date
        
        where_clause = " AND ".join(conditions) if conditions else "1=1"
        
        # Query logs
        stmt = text(f"""
            SELECT id, credential_id, accessed_by, service_name, access_type,
                   ip_address, user_agent, request_id, accessed_at, success,
                   error_message, metadata
            FROM credential_access_logs
            WHERE {where_clause}
            ORDER BY accessed_at DESC
            LIMIT :limit OFFSET :offset
        """)
        
        result = db.execute(stmt, params)
        rows = result.mappings().all()
        
        # Count total
        count_stmt = text(f"""
            SELECT COUNT(*) as total
            FROM credential_access_logs
            WHERE {where_clause}
        """)
        count_result = db.execute(count_stmt, {k: v for k, v in params.items() if k not in ('limit', 'offset')})
        total = count_result.scalar()
        
        logs = []
        for row in rows:
            # Parse metadata JSON
            metadata = {}
            if row.get("metadata"):
                try:
                    import json
                    metadata = json.loads(row["metadata"]) if isinstance(row["metadata"], str) else row["metadata"]
                except Exception:
                    pass
            
            logs.append(AccessLogResponse(
                id=UUID(row["id"]),
                credential_id=UUID(row["credential_id"]),
                accessed_by=UUID(row["accessed_by"]) if row.get("accessed_by") else None,
                service_name=row.get("service_name"),
                access_type=row["access_type"],
                ip_address=str(row["ip_address"]) if row.get("ip_address") else None,
                user_agent=row.get("user_agent"),
                request_id=UUID(row["request_id"]) if row.get("request_id") else None,
                accessed_at=row["accessed_at"],
                success=row["success"],
                error_message=row.get("error_message"),
                metadata=metadata
            ))
        
        return AccessLogListResponse(logs=logs, total=total)
    
    except Exception as e:
        logger.error(f"Error listing access logs: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list access logs"
        )

