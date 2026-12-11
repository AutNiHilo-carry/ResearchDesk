# sqlite_busy_handler

来源：https://sqlite.org/pragma.html#pragma_busy_timeout

项目编写的官方文档摘记。

SQLite 的 busy_timeout PRAGMA 是 sqlite3_busy_timeout 接口对应的配置方式。每个数据库连接只有一个 busy handler，设置该选项可能覆盖该连接先前配置的处理程序。
