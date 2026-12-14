"""AI 智能体驱动的开源软件编译适配工具。

现行结构（0.4.0）：
    cli / run.sh     入口
    bootstrap        环境门禁
    pipeline         阶段表与共享上下文
    engine           唯一编排循环
    buildsystems     CMake / Autotools / Meson / Make
    kb               依赖知识库的唯一访问入口
"""

__version__ = "0.4.0"
