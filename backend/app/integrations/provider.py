class DisabledProvider:
    """M1 默认适配器。模型与外部数据服务关闭时，业务层不调用它。"""

    name = "disabled"

    def is_enabled(self) -> bool:
        return False
