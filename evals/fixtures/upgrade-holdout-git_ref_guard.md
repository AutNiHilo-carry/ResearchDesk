# git_ref_guard

来源：https://git-scm.com/docs/git-update-ref

项目编写的官方文档摘记。

git update-ref 接受期望的旧对象 ID，仅当引用仍匹配旧值时更新。事务会先获取所需引用锁并检查旧值；可全部锁定并匹配时才执行修改，否则不修改。多引用事务执行时，并发读者仍可能只看到其中一部分更新。
