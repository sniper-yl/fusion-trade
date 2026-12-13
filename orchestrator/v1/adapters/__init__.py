"""orchestrator/v1 · adapters —— 推送面可插拔适配器包（DS-DEV-316，设计 §4）

分层（设计 §4.2）：数据面（tasks/hold/回执文件 + advance）是唯一事实源；
本包只做「告诉角色有单、去读」的指针投递，允许整体缺失（不变量 4）。
适配器不存在写回执文件的代码路径——落盘权属执行方会话（机制见 safeio 与 v1bridge 文档）。
契约与异常语义见 `adapters/base.py`；配置加载见 `adapters/loader.py`。
"""
