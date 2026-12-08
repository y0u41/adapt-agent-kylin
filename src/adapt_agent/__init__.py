"""AI 智能体驱动的开源软件编译适配工具（初赛 MVP）。

模块划分（对应 docs/plans/初赛计划.md 第 5 节）：
    profiler  源码工程感知：构建系统、依赖声明、关键文件
    prober    环境探测：已装包、pkg-config、工具链版本
    differ    差异建模：声明 vs 环境，输出缺失/版本不符/未知映射 + 决策五元组
    reporter  证据化报告：Markdown
    cli       一键入口
"""

__version__ = "0.3.0"
