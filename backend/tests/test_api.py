import os
import sys

os.environ["DATABASE_URL"] = "sqlite:///./test.db"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.models import User, Admin, Conversation, Message, PersonaRule, MessageAudit
from app.security import get_password_hash

SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture()
def db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db):
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    del app.dependency_overrides[get_db]


@pytest.fixture()
def test_user(db):
    user = User(
        username="testuser",
        email="test@example.com",
        hashed_password=get_password_hash("test123456"),
        is_active=True
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def test_persona_rule(db):
    rule = PersonaRule(
        version="v1.0.0",
        system_prompt="你是一个魅魔",
        speech_pattern="suffix:♡ | replace:我->人家",
        is_production=True,
        description="测试版本"
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@pytest.fixture()
def user_token(client, test_user):
    response = client.post(
        "/api/auth/login",
        json={"username": "testuser", "password": "test123456"}
    )
    return response.json()["access_token"]


@pytest.fixture()
def admin_token(client, db):
    admin = Admin(
        username="admin",
        hashed_password=get_password_hash("admin123")
    )
    db.add(admin)
    db.commit()

    response = client.post(
        "/api/admin/login",
        json={"username": "admin", "password": "admin123"}
    )
    return response.json()["access_token"]


class TestAuth:
    def test_register_success(self, client):
        response = client.post(
            "/api/auth/register",
            json={
                "username": "newuser",
                "email": "new@example.com",
                "password": "password123"
            }
        )
        assert response.status_code == 201
        data = response.json()
        assert data["username"] == "newuser"
        assert data["email"] == "new@example.com"
        assert "hashed_password" not in data

    def test_register_duplicate_username(self, client, test_user):
        response = client.post(
            "/api/auth/register",
            json={
                "username": "testuser",
                "email": "another@example.com",
                "password": "password123"
            }
        )
        assert response.status_code == 400

    def test_login_success(self, client, test_user):
        response = client.post(
            "/api/auth/login",
            json={"username": "testuser", "password": "test123456"}
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_login_wrong_password(self, client, test_user):
        response = client.post(
            "/api/auth/login",
            json={"username": "testuser", "password": "wrongpass"}
        )
        assert response.status_code == 401


class TestConversations:
    def test_create_conversation(self, client, user_token):
        response = client.post(
            "/api/conversations",
            json={"title": "测试会话"},
            headers={"Authorization": f"Bearer {user_token}"}
        )
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "测试会话"
        assert data["is_archived"] == False
        assert data["message_count"] == 0

    def test_list_conversations(self, client, user_token, db, test_user):
        for i in range(5):
            conv = Conversation(user_id=test_user.id, title=f"会话{i}")
            db.add(conv)
        db.commit()

        response = client.get(
            "/api/conversations?page=1&page_size=10",
            headers={"Authorization": f"Bearer {user_token}"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 5
        assert len(data["items"]) == 5

    def test_update_conversation_title(self, client, user_token, db, test_user):
        conv = Conversation(user_id=test_user.id, title="旧标题")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        response = client.patch(
            f"/api/conversations/{conv.id}",
            json={"title": "新标题"},
            headers={"Authorization": f"Bearer {user_token}"}
        )
        assert response.status_code == 200
        assert response.json()["title"] == "新标题"

    def test_archive_conversation(self, client, user_token, db, test_user):
        conv = Conversation(user_id=test_user.id, title="测试会话")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        response = client.patch(
            f"/api/conversations/{conv.id}",
            json={"is_archived": True},
            headers={"Authorization": f"Bearer {user_token}"}
        )
        assert response.status_code == 200
        assert response.json()["is_archived"] == True


class TestMessages:
    def test_send_message(self, client, user_token, db, test_user, test_persona_rule):
        conv = Conversation(user_id=test_user.id, title="测试会话")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        response = client.post(
            f"/api/conversations/{conv.id}/messages",
            json={
                "content": "你好，魅魔",
                "client_msg_id": "test_msg_001"
            },
            headers={"Authorization": f"Bearer {user_token}"}
        )
        assert response.status_code == 200
        data = response.json()
        assert "user_message" in data
        assert "assistant_message" in data
        assert data["user_message"]["role"] == "user"
        assert data["assistant_message"]["role"] == "assistant"
        assert data["user_message"]["content"] == "你好，魅魔"

    def test_idempotent_message(self, client, user_token, db, test_user, test_persona_rule):
        conv = Conversation(user_id=test_user.id, title="测试会话")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        msg_id = "test_idempotent_001"

        response1 = client.post(
            f"/api/conversations/{conv.id}/messages",
            json={"content": "测试幂等", "client_msg_id": msg_id},
            headers={"Authorization": f"Bearer {user_token}"}
        )
        assert response1.status_code == 200

        response2 = client.post(
            f"/api/conversations/{conv.id}/messages",
            json={"content": "测试幂等", "client_msg_id": msg_id},
            headers={"Authorization": f"Bearer {user_token}"}
        )
        assert response2.status_code == 200

        msg_count = db.query(Message).filter(
            Message.conversation_id == conv.id
        ).count()
        assert msg_count == 2

    def test_list_messages_pagination(self, client, user_token, db, test_user, test_persona_rule):
        conv = Conversation(user_id=test_user.id, title="测试会话")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        for i in range(10):
            user_msg = Message(
                conversation_id=conv.id,
                user_id=test_user.id,
                role="user",
                content=f"消息{i}",
                client_msg_id=f"msg_{i}"
            )
            assistant_msg = Message(
                conversation_id=conv.id,
                user_id=test_user.id,
                role="assistant",
                content=f"回复{i}",
                persona_rule_version="v1.0.0"
            )
            db.add(user_msg)
            db.add(assistant_msg)
        db.commit()

        response = client.get(
            f"/api/conversations/{conv.id}/messages?page=1&page_size=5",
            headers={"Authorization": f"Bearer {user_token}"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 20
        assert len(data["items"]) == 5
        assert data["has_more"] == True

    def test_soft_delete_message(self, client, user_token, db, test_user, test_persona_rule):
        conv = Conversation(user_id=test_user.id, title="测试会话")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        msg = Message(
            conversation_id=conv.id,
            user_id=test_user.id,
            role="user",
            content="待删除",
            client_msg_id="delete_test"
        )
        db.add(msg)
        db.commit()
        db.refresh(msg)

        response = client.delete(
            f"/api/messages/{msg.id}",
            headers={"Authorization": f"Bearer {user_token}"}
        )
        assert response.status_code == 204

        deleted_msg = db.query(Message).filter(Message.id == msg.id).first()
        assert deleted_msg.is_deleted == True

    def test_archived_conversation_readonly(self, client, user_token, db, test_user, test_persona_rule):
        conv = Conversation(user_id=test_user.id, title="归档会话", is_archived=True)
        db.add(conv)
        db.commit()
        db.refresh(conv)

        response = client.post(
            f"/api/conversations/{conv.id}/messages",
            json={"content": "测试", "client_msg_id": "archive_test"},
            headers={"Authorization": f"Bearer {user_token}"}
        )
        assert response.status_code == 400
        assert "归档" in response.json()["detail"]


class TestAdmin:
    def test_admin_login(self, client, admin_token):
        assert admin_token is not None

    def test_audit_messages(self, client, admin_token, db, test_user, test_persona_rule):
        conv = Conversation(user_id=test_user.id, title="测试会话")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        for i in range(5):
            user_msg = Message(
                conversation_id=conv.id,
                user_id=test_user.id,
                role="user",
                content=f"用户消息{i}",
                client_msg_id=f"audit_msg_{i}"
            )
            db.add(user_msg)
            db.flush()

            assistant_msg = Message(
                conversation_id=conv.id,
                user_id=test_user.id,
                role="assistant",
                content=f"助理回复{i}",
                persona_rule_version="v1.0.0"
            )
            db.add(assistant_msg)
            db.flush()

            audit = MessageAudit(
                message_id=assistant_msg.id,
                original_content=f"原始内容{i}",
                processed_content=f"处理后内容{i}",
                persona_rule_version="v1.0.0",
                speech_pattern_before=f"原始{i}",
                speech_pattern_after=f"口癖后{i}",
                sensitive_filtered=False
            )
            db.add(audit)
        db.commit()

        response = client.get(
            "/api/admin/messages?page=1&page_size=10",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 5

    def test_message_diff(self, client, admin_token, db, test_user, test_persona_rule):
        conv = Conversation(user_id=test_user.id, title="测试会话")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        assistant_msg = Message(
            conversation_id=conv.id,
            user_id=test_user.id,
            role="assistant",
            content="处理后内容",
            persona_rule_version="v1.0.0"
        )
        db.add(assistant_msg)
        db.flush()

        audit = MessageAudit(
            message_id=assistant_msg.id,
            original_content="原始内容",
            processed_content="处理后内容",
            persona_rule_version="v1.0.0",
            speech_pattern_before="原始内容",
            speech_pattern_after="口癖后内容",
            sensitive_filtered=False
        )
        db.add(audit)
        db.commit()
        db.refresh(assistant_msg)

        response = client.get(
            f"/api/admin/messages/{assistant_msg.id}/diff",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["original_content"] == "原始内容"
        assert data["processed_content"] == "处理后内容"
        assert data["speech_pattern_before"] == "原始内容"
        assert data["speech_pattern_after"] == "口癖后内容"

    def test_export_csv(self, client, admin_token, db, test_user, test_persona_rule):
        conv = Conversation(user_id=test_user.id, title="测试会话")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        for i in range(3):
            assistant_msg = Message(
                conversation_id=conv.id,
                user_id=test_user.id,
                role="assistant",
                content=f"回复{i}",
                persona_rule_version="v1.0.0"
            )
            db.add(assistant_msg)
            db.flush()

            audit = MessageAudit(
                message_id=assistant_msg.id,
                original_content=f"原始{i}",
                processed_content=f"处理{i}",
                persona_rule_version="v1.0.0",
                sensitive_filtered=False
            )
            db.add(audit)
        db.commit()

        response = client.get(
            "/api/admin/export/csv",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert response.status_code == 200
        assert "text/csv" in response.headers["content-type"]
        assert "消息ID" in response.text

    def test_persona_rule_management(self, client, admin_token):
        response = client.post(
            "/api/admin/persona-rules",
            json={
                "version": "v2.0.0",
                "system_prompt": "新版本人设",
                "speech_pattern": "suffix:～",
                "description": "新版本"
            },
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert response.status_code == 200
        assert response.json()["version"] == "v2.0.0"

        response = client.post(
            "/api/admin/persona-rules/v2.0.0/set-production",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert response.status_code == 200
        assert response.json()["is_production"] == True

    def test_stats(self, client, admin_token):
        response = client.get(
            "/api/admin/stats",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert response.status_code == 200
        data = response.json()
        assert "total_users" in data
        assert "total_conversations" in data
        assert "total_messages" in data
        assert "total_audits" in data


class TestMessagePipeline:
    def test_pipeline_creates_audit(self, client, user_token, db, test_user, test_persona_rule):
        conv = Conversation(user_id=test_user.id, title="测试会话")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        client.post(
            f"/api/conversations/{conv.id}/messages",
            json={"content": "测试流水线", "client_msg_id": "pipeline_test"},
            headers={"Authorization": f"Bearer {user_token}"}
        )

        audit_count = db.query(MessageAudit).count()
        assert audit_count > 0

    def test_sensitive_word_filter(self, db, test_persona_rule):
        from app.services.message_pipeline import SensitiveFilterService

        text = "这句话有脏话"
        filtered, has_sensitive = SensitiveFilterService.filter(text)
        assert has_sensitive == True
        assert "脏话" not in filtered
        assert "*" in filtered

    def test_speech_pattern_application(self, db, test_persona_rule):
        from app.services.message_pipeline import SpeechPatternService

        text = "我喜欢这个"
        pattern = "suffix:♡ | replace:我->人家"
        result = SpeechPatternService.apply_speech_pattern(text, pattern)
        assert "人家" in result
        assert result.endswith("♡")
