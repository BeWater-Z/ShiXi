# HEARTBEAT.md - 全局日志屏蔽规则

## 日志等级
- 全局日志级别: ERROR（仅输出错误）
- 禁止日志类别:
  - ❌ DEBUG: 全部屏蔽
  - ❌ INFO: 全部屏蔽（含爬虫请求、页面解析、DOM源码、请求间隔）
  - ❌ WARNING: 全部屏蔽
  - ✅ ERROR: 仅保留（输出到 /dev/null 或 stderr 过滤）
- 对话窗口: 禁止任何日志输出、乱码、堆栈报错

## 实现方式
在 spider.py 中使用 logging 模块强制设定：
```python
logging.getLogger().setLevel(logging.ERROR)
logging.getLogger('urllib3').setLevel(logging.ERROR)
logging.getLogger('requests').setLevel(logging.ERROR)
```

## 心跳检查
该Agent不需要心跳检查，由用户指令驱动触发。
