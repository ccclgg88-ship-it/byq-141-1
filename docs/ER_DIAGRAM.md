# ER 图 (Entity Relationship Diagram)

## 数据库表结构

```
┌─────────────┐       ┌──────────────────┐       ┌──────────────┐
│    users    │       │  conversations   │       │   messages   │
├─────────────┤       ├──────────────────┤       ├──────────────┤
│ id (PK)     │◄──────│ id (PK)          │◄──────│ id (PK)      │
│ username    │  1:N  │ user_id (FK)     │  1:N  │ conversation │
│ email       │       │ title            │       │   _id (FK)   │
│ hashed_pwd  │       │ is_archived      │       │ user_id (FK) │
│ is_active   │       │ message_count    │       │ role         │
│ is_admin    │       │ created_at       │       │ content      │
│ created_at  │       │ updated_at       │       │ client_msg_id│
│ updated_at  │       └──────────────────┘       │ persona_rule │
└─────────────┘                                   │   _version   │
                                                  │ is_deleted   │
                                                  │ created_at   │
                                                  └──────┬───────┘
                                                         │ 1:1
                                                         ▼
                                                  ┌──────────────┐
                                                  │message_audits│
                                                  ├──────────────┤
                                                  │ id (PK)      │
                                                  │ message_id   │
                                                  │   (FK)       │
                                                  │ original_    │
                                                  │   content    │
                                                  │ processed_   │
                                                  │   content    │
                                                  │ persona_rule │
                                                  │   _version   │
                                                  │ speech_      │
                                                  │   pattern_   │
                                                  │   before     │
                                                  │ speech_      │
                                                  │   pattern_   │
                                                  │   after      │
                                                  │ sensitive_   │
                                                  │   filtered   │
                                                  │ created_at   │
                                                  └──────────────┘

┌─────────────┐
│   admins    │
├─────────────┤
│ id (PK)     │
│ username    │
│ hashed_pwd  │
│ created_at  │
└─────────────┘

┌─────────────┐
│persona_rules│
├─────────────┤
│ id (PK)     │
│ version     │
│ system_     │
│   prompt    │
│ speech_     │
│   pattern   │
│ is_production│
│ description │
│ created_at  │
│ updated_at  │
└─────────────┘
```

## 表关系说明

### 1. users（用户表）
- 存储主人账号信息
- 与 conversations 为 1:N 关系（一个用户多个会话）
- 与 messages 为 1:N 关系（一个用户多条消息）

### 2. conversations（会话表）
- 存储用户与魅魔的会话
- user_id 外键关联用户
- is_archived 标记归档状态
- message_count 记录消息数量（便于快速校验上限）

### 3. messages（消息表）
- 存储所有消息（用户消息 + 助理回复）
- conversation_id 外键关联会话
- role: "user" 或 "assistant"
- client_msg_id 客户端消息ID，用于幂等性保证
- persona_rule_version 记录使用的人设规则版本
- is_deleted 软删除标记
- 索引：conversation_id + created_at（分页查询优化）

### 4. message_audits（消息审计表）
- 每条助理回复对应一条审计记录
- 存储原始内容、处理后内容、口癖前后对比
- 保留完整处理链路，用于审计和 Diff 展示
- sensitive_filtered 标记是否经过敏感词过滤

### 5. persona_rules（人设规则表）
- 存储不同版本的魅魔人设
- version 版本号（如 v1.0.0）
- system_prompt 系统提示词
- speech_pattern 口癖模式（suffix/prefix/replace 规则）
- is_production 标记当前生产版本
- 支持版本灰度切换

### 6. admins（管理员表）
- 存储管理后台账号
- 独立于普通用户体系

## 关键设计约束

1. **幂等性**：messages.client_msg_id 唯一索引，保证重复请求不重复创建
2. **软删除**：messages.is_deleted 标记删除，数据保留
3. **审计保留**：message_audits 保留完整处理链路，不随消息删除
4. **会话上限**：单会话 5000 条消息，超出需新建会话
5. **版本管理**：人设规则支持多版本，生产版本唯一

## 索引设计

| 表名 | 索引 | 用途 |
|------|------|------|
| users | idx_user_username | 用户名快速查询 |
| users | idx_user_email | 邮箱快速查询 |
| conversations | idx_conv_user_id | 用户会话列表 |
| conversations | idx_conv_user_archived | 过滤归档会话 |
| messages | idx_msg_conv_created | 会话内消息分页 |
| messages | idx_msg_client_msg_id | 幂等性校验 |
| message_audits | idx_audit_msg_id | 按消息查审计 |
| message_audits | idx_audit_created_at | 按时间范围审计 |
| persona_rules | idx_rule_version | 版本查询 |
| persona_rules | idx_rule_production | 生产版本快速获取 |
