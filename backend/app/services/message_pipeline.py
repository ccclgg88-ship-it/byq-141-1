import re
from typing import Optional, Tuple
from sqlalchemy.orm import Session
from app.models import PersonaRule, Message, Conversation
from app.config import settings
import random


class PersonaRuleService:
    @staticmethod
    def get_production_rule(db: Session) -> Optional[PersonaRule]:
        return db.query(PersonaRule).filter(PersonaRule.is_production == True).first()

    @staticmethod
    def get_rule_by_version(db: Session, version: str) -> Optional[PersonaRule]:
        return db.query(PersonaRule).filter(PersonaRule.version == version).first()

    @staticmethod
    def create_rule(db: Session, version: str, system_prompt: str,
                    speech_pattern: str, description: str = None) -> PersonaRule:
        rule = PersonaRule(
            version=version,
            system_prompt=system_prompt,
            speech_pattern=speech_pattern,
            description=description
        )
        db.add(rule)
        db.commit()
        db.refresh(rule)
        return rule

    @staticmethod
    def set_production_version(db: Session, version: str) -> Optional[PersonaRule]:
        db.query(PersonaRule).update({"is_production": False})
        rule = db.query(PersonaRule).filter(PersonaRule.version == version).first()
        if rule:
            rule.is_production = True
            db.commit()
            db.refresh(rule)
        return rule


class SensitiveFilterService:
    SENSITIVE_WORDS = ["脏话", "违禁词", "违法", "违规", "操", "妈的", "去死"]

    @classmethod
    def filter(cls, text: str) -> Tuple[str, bool]:
        filtered = text
        has_sensitive = False
        for word in cls.SENSITIVE_WORDS:
            if word in filtered:
                has_sensitive = True
                filtered = filtered.replace(word, "*" * len(word))
        return filtered, has_sensitive


class LLMMockService:
    TEMPLATES = [
        "主人～{user_input}，人家好喜欢跟主人聊天呢～",
        "啊啦～主人说的是{user_input}吗？魅魔可是很懂主人的心思哦♡",
        "唔...{user_input}...主人真是坏心眼呢～不过人家喜欢♡",
        "嘻嘻～主人说「{user_input}」，魅魔都记下来了哦，要好好服侍主人呢～",
        "主人～人家听到了哦～{user_input}，要抱抱才能继续呢♡",
        "啊啦啊啦～主人的指令是{user_input}吗？魅魔这就去办～",
        "主人～人家虽然是魅魔，但也很听主人话的哦～{user_input}，记住了♡",
    ]

    @classmethod
    def generate_response(cls, user_message: str, system_prompt: str) -> str:
        template = random.choice(cls.TEMPLATES)
        response = template.format(user_input=user_message[:50] if len(user_message) > 50 else user_message)
        return response


class SpeechPatternService:
    @staticmethod
    def apply_speech_pattern(text: str, speech_pattern: str) -> str:
        if not speech_pattern or not speech_pattern.strip():
            raise ValueError("口癖规则不能为空")

        result = text
        has_pattern = False

        pattern_parts = speech_pattern.split("|")
        for part in pattern_parts:
            part = part.strip()
            if not part:
                continue

            if part.startswith("suffix:"):
                has_pattern = True
                suffix = part.replace("suffix:", "").strip()
                if not result.endswith(suffix):
                    result = result + suffix
            elif part.startswith("prefix:"):
                has_pattern = True
                prefix = part.replace("prefix:", "").strip()
                if not result.startswith(prefix):
                    result = prefix + result
            elif part.startswith("replace:"):
                has_pattern = True
                replace_part = part.replace("replace:", "").strip()
                if "->" in replace_part:
                    old, new = replace_part.split("->", 1)
                    result = result.replace(old.strip(), new.strip())
            else:
                raise ValueError(f"无效的口癖规则: {part}")

        if not has_pattern:
            raise ValueError("口癖规则为空或无效")

        return result


class MessagePipelineService:
    def __init__(self, db: Session):
        self.db = db

    def process_message(self, user_id: int, conversation_id: int,
                        user_content: str, client_msg_id: str):
        from app.models import MessageAudit

        rule = PersonaRuleService.get_production_rule(self.db)
        if not rule:
            raise ValueError("未找到生产环境的人设规则")

        conversation = self.db.query(Conversation).filter(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id
        ).first()
        if not conversation:
            raise ValueError("会话不存在")

        if conversation.is_archived:
            raise ValueError("归档会话只读，无法发送消息")

        if conversation.message_count >= settings.MAX_MESSAGES_PER_SESSION:
            raise ValueError(f"单会话消息上限为{settings.MAX_MESSAGES_PER_SESSION}条，请新建会话")

        existing_msg = self.db.query(Message).filter(
            Message.client_msg_id == client_msg_id
        ).first()
        if existing_msg:
            user_msg = existing_msg
            assistant_msg = self.db.query(Message).filter(
                Message.conversation_id == conversation_id,
                Message.role == "assistant",
                Message.id > user_msg.id
            ).order_by(Message.id.asc()).first()
            return user_msg, assistant_msg

        try:
            user_message = Message(
                conversation_id=conversation_id,
                user_id=user_id,
                role="user",
                content=user_content,
                client_msg_id=client_msg_id,
                persona_rule_version=rule.version
            )
            self.db.add(user_message)
            self.db.flush()

            raw_response = LLMMockService.generate_response(
                user_content, rule.system_prompt
            )

            speech_before = raw_response
            speech_after = SpeechPatternService.apply_speech_pattern(
                raw_response, rule.speech_pattern
            )

            filtered_content, sensitive_filtered = SensitiveFilterService.filter(speech_after)

            assistant_message = Message(
                conversation_id=conversation_id,
                user_id=user_id,
                role="assistant",
                content=filtered_content,
                persona_rule_version=rule.version
            )
            self.db.add(assistant_message)
            self.db.flush()

            audit = MessageAudit(
                message_id=assistant_message.id,
                original_content=raw_response,
                processed_content=filtered_content,
                persona_rule_version=rule.version,
                speech_pattern_before=speech_before,
                speech_pattern_after=speech_after,
                sensitive_filtered=sensitive_filtered
            )
            self.db.add(audit)

            conversation.message_count += 2

            self.db.commit()
            self.db.refresh(user_message)
            self.db.refresh(assistant_message)

            return user_message, assistant_message

        except Exception as e:
            self.db.rollback()
            raise e
