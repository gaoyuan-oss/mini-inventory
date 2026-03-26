# OpenSpec AGENTS.md

## 🤖 AI 代理指南

作为参与此项目的 AI，你必须严格遵循 **OpenSpec (规范驱动开发)** 流程。这意味着：

1.  **规范先行**: 在编写或修改任何代码之前，必须确保相关功能在 `openspec/specs/` 下有对应的详细说明。
2.  **变更提案**: 所有代码变更必须通过 `openspec/changes/` 下的 **Proposal** 进行。一个典型的 Proposal 包含：
    -   `proposal.md`: 解释 **Why** (原因) 和 **What** (改动内容)。
    -   `tasks.md`: 具体的执行步骤列表。
    -   `specs/`: 对相关规范文件的差异更改。
3.  **保持同步**: 代码实现完成后，应更新主规范文件并归档提案。
4.  **架构一致性**: 任何重大决策应记录在 `openspec/architecture/DECISIONS.md`。

## 🛠️ 项目特定原则

-   **技术栈**: Django + SQLite + Vanilla CSS。
-   **代码风格**: 保持简洁 (KISS)，避免过度封装。
-   **语言**: 文档、注释和 UI 优先使用中文。
