# postgres_pitr_window

来源：https://www.postgresql.org/docs/18/continuous-archiving.html

项目编写的官方文档摘记。

PostgreSQL 18 的时间点恢复以基础备份和连续归档 WAL 为基础。成功恢复需要从基础备份开始至少覆盖到目标点的连续 WAL。不能用当前基础备份恢复到它仍在进行的时点，应选更早的基础备份并重放 WAL 至目标点。
