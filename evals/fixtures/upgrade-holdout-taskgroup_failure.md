# taskgroup_failure

来源：https://docs.python.org/3.11/library/asyncio-task.html#task-groups

项目编写的官方文档摘记。

在 Python 3.11 的 TaskGroup 中，首个子任务因 CancelledError 以外的异常失败后，其余任务进入取消流程，任务组等待所有任务结束。普通异常汇总为 ExceptionGroup 或 BaseExceptionGroup。KeyboardInterrupt 和 SystemExit 触发取消及等待后，原异常重新抛出。
