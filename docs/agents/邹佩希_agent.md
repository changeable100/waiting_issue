# 邹佩希的agent对接任务

先阅读 `docs/project/FIVE_MEMBER_PLAN.md`、`docs/project/COLLABORATION.md` 和AGENTS.md。完整任务与验收以五人方案为准，规划目录不代表已经实现。技术机制及T1与T3双向预测等按钟靓童技术规范与团队评审落实，本次职责同步不代替技术决定。

主责仿真核心、状态流转、通用机制、模型输入校验和逻辑测试。维护locker_model/model.py、service.py、adapters.py、__init__.py、tests/test_model.py、docs/02_contract.md，以及examples/、prepare_examples.py等合成基线。

完善初始占用、预热、统计窗口与排空机制；正确读取陆遥配置，为陈子吉提供候选评价接口，为王泽宇提供稳定计算入口。新机制由策略需求和样例驱动，通用实现留在模型模块。不包揽原始数据清洗、正式服务或复杂优化搜索。evaluation.py的实证评价维护由陆遥负责。

验收：手算案例、时序、容量边界、订单与释放状态、多柜隔离、种子复现和非法输入等逻辑检查通过；新初始状态有案例；单轮轨迹与多轮统计范围明确。提交模型章节、接口示例与局限，不将规划中的计算能力描述为已实现。
