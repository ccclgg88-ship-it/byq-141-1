# 消息流水线说明

## 概述

魅魔 IM 消息生成流水线是一个多阶段处理管道，负责将用户输入转化为符合魅魔人设的回复。
整个流水线保证原子性：任何阶段失败则整单回滚，不入库。

## 流水线流程图

```
┌─────────────────────────────────────────────────────────────────────┐
│                        消息生成流水线                               │
└─────────────────────────────────────────────────────────────────────┘

                用户发送消息 (带 client_msg_id)
                              │
                              ▼
                    ┌───────────────────┐
                    │   1. 幂等性校验    │  检查 client_msg_id 是否已存在
                    │  (Idempotency)    │  存在则直接返回历史消息
                    └─────────┬─────────┘
                              │ 新消息
                              ▼
                    ┌───────────────────┐
                    │ 2. 取人设规则      │
                    │  (Get Persona)    │  从 persona_rules 表读取
                    │                   │  is_production = true 的版本
                    └─────────┬─────────┘
                              │
                              ▼
                    ┌───────────────────┐
                    │ 3. LLM 生成回复    │  调用 LLM / Mock 模板
                    │  (Generate)       │  基于人设规则生成原始回复
                    └─────────┬─────────┘
                              │
                              ▼
                    ┌───────────────────┐
                    │ 4. 口癖追加        │  应用 speech_pattern 规则
                    │  (Speech Pattern)  │  - suffix: 后缀追加
                    │                   │  - prefix: 前缀追加
                    │                   │  - replace: 文本替换
                    └─────────┬─────────┘
                              │
                              ▼
                    ┌───────────────────┐
                    │ 5. 敏感词过滤      │
                    │ (Sensitive Filter)│  替换敏感词为 ***
                    │                   │  标记 sensitive_filtered
                    └─────────┬─────────┘
                              │
                              ▼
                    ┌───────────────────┐
                    │ 6. 入库 + 审计     │  写入 messages 表
                    │  (Save & Audit)   │  写入 message_audits 表
                    │                   │  更新会话 message_count
                    └─────────┬─────────┘
                              │
                              ▼
                        返回给用户

                              │
                    ┌───────────────────┐
                    │  事务回滚机制      │
                    │  (Rollback)       │  任一阶段失败 → 全部回滚
                    │                   │  口癖追加失败必回滚
                    └───────────────────┘
```

## 各阶段详解

### 阶段 1：幂等性校验 (Idempotency)

**目的**：防止客户端重试导致重复消息

**实现方式**：
- 客户端每次发送消息必须携带唯一的 `client_msg_id`
- 数据库 `messages` 表的 `client_msg_id` 字段设置唯一索引
- 接收到消息后先查询是否存在该 `client_msg_id`
- 若已存在，直接返回历史消息（用户消息 + 对应助理回复）
- 若不存在，继续后续流程

**错误码**：无（幂等成功时透明返回）

---

### 阶段 2：取人设规则 (Get Persona Rule)

**目的**：获取当前生效的魅魔人设版本

**实现方式**：
- 从 `persona_rules` 表查询 `is_production = true` 的记录
- 同一时间只有一个生产版本
- 返回规则包含：
  - `system_prompt`: 系统提示词（人设描述）
  - `speech_pattern`: 口癖模式（追加/替换规则）
  - `version`: 版本号

**异常处理**：
- 若未找到生产版本，抛出 400 错误
- 版本号记录到消息的 `persona_rule_version` 字段

---

### 阶段 3：LLM 生成回复 (Generate Response)

**目的**：基于人设和用户输入生成回复内容

**实现方式**：
- 当前使用 Mock 模板引擎（随机选择回复模板）
- 模板中嵌入用户输入摘要
- 可无缝替换为真实 LLM API 调用

**Mock 模板示例**：
```
主人～{user_input}，人家好喜欢跟主人聊天呢～
啊啦～主人说的是{user_input}吗？魅魔可是很懂主人的心思哦♡
```

**可扩展性**：
- 未来可接入 OpenAI / 文心一言 / 通义千问等
- 只需替换 `LLMMockService.generate_response` 方法

---

### 阶段 4：口癖追加 (Speech Pattern)

**目的**：为回复添加魅魔特有的口癖风格

**规则格式**：`规则类型1:值 | 规则类型2:值`

**支持的规则类型**：

| 类型 | 格式 | 示例 | 效果 |
|------|------|------|------|
| suffix | suffix:后缀 | suffix:♡ | 在文本末尾追加后缀 |
| prefix | prefix:前缀 | prefix:啊啦～ | 在文本开头追加前缀 |
| replace | replace:旧->新 | replace:我->人家 | 替换所有匹配文本 |

**示例**：
```
输入文本：我喜欢主人
口癖规则：suffix:♡ | replace:我->人家
输出结果：人家喜欢主人♡
```

**异常处理**：
- 若口癖追加后内容无变化（与原始内容相同），视为失败
- **口癖追加失败整单回滚**（业务约束）
- 抛出 RuntimeError，触发事务回滚

---

### 阶段 5：敏感词过滤 (Sensitive Filter)

**目的**：过滤回复中的敏感/违规内容

**实现方式**：
- 内置敏感词列表（可配置）
- 遍历所有敏感词，替换为等长 `*`
- 标记 `sensitive_filtered` 布尔值

**敏感词列表**（可通过配置扩展）：
```
脏话, 违禁词, 违法, 违规, 操, 妈的, 去死
```

**审计记录**：
- 过滤前内容存入 `speech_pattern_after`
- 过滤后内容存入 `processed_content`
- 是否过滤标记存入 `sensitive_filtered`

---

### 阶段 6：入库 + 审计 (Save & Audit)

**目的**：持久化消息和审计记录

**写入内容**：

1. **用户消息** (role = "user")
   - content: 用户原始输入
   - client_msg_id: 客户端消息ID
   - persona_rule_version: 使用的规则版本

2. **助理回复** (role = "assistant")
   - content: 最终处理后的内容
   - persona_rule_version: 使用的规则版本

3. **审计记录** (message_audits)
   - message_id: 关联助理消息ID
   - original_content: LLM 原始输出
   - processed_content: 最终入库内容
   - speech_pattern_before: 口癖追加前
   - speech_pattern_after: 口癖追加后
   - sensitive_filtered: 是否过滤敏感词
   - persona_rule_version: 规则版本

4. **会话计数更新**
   - conversation.message_count += 2

## 事务与回滚

### 事务边界

整个消息生成流程在一个数据库事务内完成：

```python
try:
    # 所有数据库操作在同一事务中
    db.add(user_message)
    db.add(assistant_message)
    db.add(audit_record)
    conversation.message_count += 2
    db.commit()  # 全部成功才提交
except Exception as e:
    db.rollback()  # 任何失败全部回滚
    raise e
```

### 回滚场景

| 场景 | 是否回滚 | 说明 |
|------|----------|------|
| 人设规则不存在 | ✅ 是 | 无法生成回复 |
| 会话不存在 | ✅ 是 | 无效会话 |
| 会话已归档 | ✅ 是 | 归档会话只读 |
| 消息数达上限 | ✅ 是 | 单会话 5000 条限制 |
| 口癖追加失败 | ✅ 是 | **强制回滚**（业务约束） |
| 数据库写入失败 | ✅ 是 | 系统异常 |
| 敏感词过滤 | ❌ 否 | 正常处理流程，过滤后继续 |

### 数据一致性保证

- 用户消息、助理消息、审计记录 **同时成功或同时失败**
- 会话消息计数与实际消息数一致
- 幂等性保证：重复请求不会导致数据重复

## 性能与限制

### 单会话消息上限
- 限制：5000 条
- 超限提示：请新建会话
- 目的：防止单会话过大影响查询性能

### CSV 导出上限
- 限制：10000 条
- 超限提示：缩小筛选范围
- 目的：防止导出数据量过大

### 分页查询
- 消息列表：倒序分页（最新在前，前端反转显示）
- 支持滚动加载（上拉加载更多）
- 默认每页 50 条

## 扩展性设计

### 接入真实 LLM
只需修改 `LLMMockService` 类：
```python
class LLMService:
    @classmethod
    def generate_response(cls, user_message: str, system_prompt: str) -> str:
        # 调用真实 LLM API
        response = llm_client.chat(system_prompt, user_message)
        return response.content
```

### 扩展口癖规则
在 `SpeechPatternService.apply_speech_pattern` 中添加新规则类型。

### 扩展敏感词
修改 `SensitiveFilterService.SENSITIVE_WORDS` 或接入外部敏感词库。
