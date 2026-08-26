"""数据源实现层异常。"""


class ProviderError(RuntimeError):
    """数据源获取失败（含退避中无缓存、接口不可用等场景）。"""
