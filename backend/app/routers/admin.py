from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import Optional
from datetime import datetime
import io
import csv

from app.database import get_db
from app.schemas import (
    AdminLogin, Token, MessageDiffResponse,
    AuditMessageListResponse, PersonaRuleCreate, PersonaRuleResponse
)
from app.models import Admin, MessageAudit, Message, User, Conversation, PersonaRule
from app.security import verify_password, get_password_hash, create_access_token, get_current_admin
from app.config import settings

router = APIRouter(prefix="/admin", tags=["管理端"])


@router.post("/login", response_model=Token)
def admin_login(login_data: AdminLogin, db: Session = Depends(get_db)):
    admin = db.query(Admin).filter(Admin.username == login_data.username).first()
    if not admin or not verify_password(login_data.password, admin.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="管理员用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(
        data={
            "sub": admin.username,
            "admin_id": admin.id,
            "is_admin": True
        }
    )
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/messages", response_model=AuditMessageListResponse)
def audit_messages(
    user_id: Optional[int] = Query(None),
    keyword: Optional[str] = Query(None),
    start_time: Optional[datetime] = Query(None),
    end_time: Optional[datetime] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    query = db.query(MessageAudit).join(Message, MessageAudit.message_id == Message.id)

    if user_id:
        query = query.filter(Message.user_id == user_id)

    if keyword:
        query = query.filter(
            (MessageAudit.original_content.contains(keyword)) |
            (MessageAudit.processed_content.contains(keyword))
        )

    if start_time:
        query = query.filter(MessageAudit.created_at >= start_time)

    if end_time:
        query = query.filter(MessageAudit.created_at <= end_time)

    total = query.count()
    audits = query.order_by(MessageAudit.created_at.desc()) \
        .offset((page - 1) * page_size) \
        .limit(page_size) \
        .all()

    return AuditMessageListResponse(
        items=audits,
        total=total,
        page=page,
        page_size=page_size
    )


@router.get("/messages/{message_id}/diff", response_model=MessageDiffResponse)
def get_message_diff(
    message_id: int,
    current_admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    audit = db.query(MessageAudit).filter(
        MessageAudit.message_id == message_id
    ).first()

    if not audit:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="未找到该消息的审计记录"
        )

    return audit


@router.get("/export/csv")
def export_messages_csv(
    user_id: Optional[int] = Query(None),
    keyword: Optional[str] = Query(None),
    start_time: Optional[datetime] = Query(None),
    end_time: Optional[datetime] = Query(None),
    current_admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    query = db.query(MessageAudit).join(Message, MessageAudit.message_id == Message.id)

    if user_id:
        query = query.filter(Message.user_id == user_id)

    if keyword:
        query = query.filter(
            (MessageAudit.original_content.contains(keyword)) |
            (MessageAudit.processed_content.contains(keyword))
        )

    if start_time:
        query = query.filter(MessageAudit.created_at >= start_time)

    if end_time:
        query = query.filter(MessageAudit.created_at <= end_time)

    total = query.count()
    if total > settings.CSV_EXPORT_MAX_ROWS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"导出数据超过上限{settings.CSV_EXPORT_MAX_ROWS}条，请缩小筛选范围"
        )

    audits = query.order_by(MessageAudit.created_at.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "消息ID", "用户ID", "原始内容", "处理后内容",
        "人设规则版本", "是否过滤敏感词", "创建时间"
    ])

    for audit in audits:
        msg = db.query(Message).filter(Message.id == audit.message_id).first()
        writer.writerow([
            audit.message_id,
            msg.user_id if msg else "",
            audit.original_content,
            audit.processed_content,
            audit.persona_rule_version or "",
            "是" if audit.sensitive_filtered else "否",
            audit.created_at.strftime("%Y-%m-%d %H:%M:%S") if audit.created_at else ""
        ])

    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f"attachment; filename=messages_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        }
    )


@router.get("/persona-rules", response_model=list[PersonaRuleResponse])
def list_persona_rules(
    current_admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    rules = db.query(PersonaRule).order_by(PersonaRule.created_at.desc()).all()
    return rules


@router.post("/persona-rules", response_model=PersonaRuleResponse)
def create_persona_rule(
    rule: PersonaRuleCreate,
    current_admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    existing = db.query(PersonaRule).filter(PersonaRule.version == rule.version).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该版本号已存在"
        )

    from app.services.message_pipeline import PersonaRuleService
    new_rule = PersonaRuleService.create_rule(
        db, rule.version, rule.system_prompt, rule.speech_pattern, rule.description
    )
    return new_rule


@router.post("/persona-rules/{version}/set-production", response_model=PersonaRuleResponse)
def set_production_rule(
    version: str,
    current_admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    from app.services.message_pipeline import PersonaRuleService
    rule = PersonaRuleService.set_production_version(db, version)
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="未找到该版本的人设规则"
        )
    return rule


@router.get("/stats")
def get_stats(
    current_admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    total_users = db.query(User).count()
    total_conversations = db.query(Conversation).count()
    total_messages = db.query(Message).filter(Message.is_deleted == False).count()
    total_audits = db.query(MessageAudit).count()

    return {
        "total_users": total_users,
        "total_conversations": total_conversations,
        "total_messages": total_messages,
        "total_audits": total_audits
    }
