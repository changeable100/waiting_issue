# 五人成员分工与协作

完整任务、主责文件、交接和验收标准见 [五人详细分工方案](FIVE_MEMBER_PLAN.md)，可下载 [Word原件](五人详细分工方案.docx)。执行安排由团队共同确认，维护归属不改变此前完成工作的归属。

## 五模块唯一主责

| 成员 | 主责 | 文件与交付 |
| --- | --- | --- |
| 王泽宇 | 正式系统、前后端、集成交付与执行进度 | backend/、web/、web_server.py、tests/test_web.py、Start_Demo.cmd；API、界面、小程序、联调和运行说明 |
| 钟靓童 | 技术路线、指标规范、采集设计和技术验收 | docs/project/、docs/research/、docs/decisions/；变量字典、文献、采集口径与技术决定 |
| 邹佩希 | 仿真核心、状态机制、接口和逻辑验证 | locker_model/model.py、service.py、adapters.py、__init__.py、tests/test_model.py、docs/02_contract.md；初始状态、预热、排空和模型输出 |
| 陆遥 | 数据清洗、参数标定、独立验证和论文统稿 | data_processing/、data/parameters/、research/validation/、locker_model/evaluation.py；来源、配置、留出集和误差报告 |
| 陈子吉 | 排队分析、配置优化与敏感性分析 | optimization/、results/optimization/、research/optimization/及优化测试；候选、约束、搜索和方案结论 |

尚不存在的目录属于规划，不表示模块已经完成。现有仿真、网页与合成实验可复用，不各自重写。

## 边界和交接

钟靓童统一规范 → 陆遥生成参数 → 邹佩希运行仿真 → 陈子吉比较方案 → 王泽宇集成展示。陆遥另用独立留出观测验证，问题回传对应主责人。

- 钟靓童组织定义字段，陆遥落实模板和参数，邹佩希落实模型协议，王泽宇落实HTTP及界面表达。
- 参数来源与实证验证由陆遥负责；事件逻辑与计算正确性由邹佩希负责。缺失情境明确报错，合成与真实结果分别标记。
- 陈子吉调用既有接口比较方案，compare_capacities保留为基础工具；新增运行机制先提出样例和预期，再由邹佩希维护通用实现。
- 王泽宇负责系统请求管理与界面，不在前端另写仿真或优化。项目执行进度与技术决定分别由王泽宇、钟靓童维护。
- 现场采集可全员轮班；论文各人供稿，陆遥统整，钟靓童检查技术一致性，不由一人重做全部实验。

每次交付说明数据、模型与方案版本、来源、种子、重复次数、测试、实际结果和局限。跨模块改动先提出需求，再由主责人实现或确认。

## 分支协作

| 分支 | 主责与状态 |
| --- | --- |
| main | 公共资料；不合入整套个人应用代码 |
| zpx/model-development | 邹佩希，已存在 |
| zlt/technical-plan | 钟靓童，已存在，保留其技术工作 |
| wzy/system-integration | 王泽宇，建议分支 |
| ly/data-calibration | 陆遥，建议分支 |
| czj/optimization | 陈子吉，建议分支 |
| integration/model | 王泽宇组织联调，建议分支 |

本次同步职责与交接说明，不创建规划分支，不修改算法、权限或技术选型。钟靓童技术分支中的方案A/B、双向预测及数据验证路径等，保留其原记录并按团队评审结果执行；本页不代替技术决定。

公共文档单独更新main；代码分支基于共同确认的基线联调，不强制推送。完整职责以五人方案为入口，既有报告保留其历史阶段含义。

## 成员agent入口

- [王泽宇](../agents/王泽宇_agent.md)
- [钟靓童](../agents/钟靓童_agent.md)
- [邹佩希](../agents/邹佩希_agent.md)
- [陆遥](../agents/陆遥_agent.md)
- [陈子吉](../agents/陈子吉_agent.md)
