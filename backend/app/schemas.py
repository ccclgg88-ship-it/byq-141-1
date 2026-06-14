from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime


class UserBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr


class UserCreate(UserBase):
    password: str = Field(..., min_length=6, max_length=100)


class UserLogin(BaseModel):
    username: str
    password: str


class UserResponse(UserBase):
    id: int
    is_active: bool
    is_admin: bool
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: Optional[int] = None
    username: Optional[str] = None
    is_admin: bool = False


class ConversationBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)


class ConversationCreate(ConversationBase):
    pass


class ConversationUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    is_archived: Optional[bool] = None


class ConversationResponse(BaseModel):
    id: int
    user_id: int
    title: str
    is_archived: bool
    message_count: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ConversationListResponse(BaseModel):
    items: List[ConversationResponse]
    total: int
    page: int
    page_size: int


class MessageBase(BaseModel):
    content: str


class MessageCreate(MessageBase):
    client_msg_id: str


class MessageResponse(BaseModel):
    id: int
    conversation_id: int
    user_id: int
    role: str
    content: str
    client_msg_id: Optional[str] = None
    persona_rule_version: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class MessageListResponse(BaseModel):
    items: List[MessageResponse]
    total: int
    page: int
    page_size: int
    has_more: bool


class SendMessageResponse(BaseModel):
    user_message: MessageResponse
    assistant_message: MessageResponse


class PersonaRuleBase(BaseModel):
    version: str
    system_prompt: str
    speech_pattern: str
    description: Optional[str] = None


class PersonaRuleCreate(PersonaRuleBase):
    pass


class PersonaRuleResponse(PersonaRuleBase):
    id: int
    is_production: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MessageDiffResponse(BaseModel):
    message_id: int
    original_content: str
    processed_content: str
    speech_pattern_before: Optional[str]
    speech_pattern_after: Optional[str]
    persona_rule_version: Optional[str]
    sensitive_filtered: bool
    created_at: datetime

    class Config:
        from_attributes = True


class AuditMessageQuery(BaseModel):
    user_id: Optional[int] = None
    keyword: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    page: int = 1
    page_size: int = 20


class AuditMessageListResponse(BaseModel):
    items: List[MessageDiffResponse]
    total: int
    page: int
    page_size: int


class AdminLogin(BaseModel):
    username: str
    password: str
