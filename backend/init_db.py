from app.database import SessionLocal, engine, Base
from app.models import Admin, PersonaRule
from app.security import get_password_hash
from app.services.message_pipeline import PersonaRuleService


def init_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        admin = db.query(Admin).filter(Admin.username == "admin").first()
        if not admin:
            admin = Admin(
                username="admin",
                hashed_password=get_password_hash("admin123")
            )
            db.add(admin)
            print("创建默认管理员账号: admin / admin123")

        rule = db.query(PersonaRule).filter(PersonaRule.version == "v1.0.0").first()
        if not rule:
            rule = PersonaRuleService.create_rule(
                db=db,
                version="v1.0.0",
                system_prompt="你是一个魅魔，你的主人向你发出指令，你需要以魅魔的口吻回应，温柔、妩媚、顺从。",
                speech_pattern="suffix:♡ | replace:我->人家 | replace:你->主人",
                description="初始版本魅魔人设"
            )
            PersonaRuleService.set_production_version(db, "v1.0.0")
            print("创建初始人设规则 v1.0.0 并设为生产版本")

        db.commit()
        print("数据库初始化完成")
    except Exception as e:
        db.rollback()
        print(f"初始化失败: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    init_db()
