# subprocess_capture_timeout

来源：https://docs.python.org/3.11/library/subprocess.html#subprocess.Popen.communicate

项目编写的官方文档摘记。

Popen.communicate 等待子进程退出并读取输出。如果等待超时，它抛出 TimeoutExpired，子进程不会自动终止。再次调用 communicate 不会丢失已经读取的输出。若要在超时后清理，应先调用 kill，再次调用 communicate 完成输出读取及等待。
communicate 会在内存缓冲输出，不适合无界输出。
