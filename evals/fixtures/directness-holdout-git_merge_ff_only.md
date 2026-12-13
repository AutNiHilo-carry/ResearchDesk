# git_merge_ff_only

来源：https://git-scm.com/docs/git-merge

项目编写的官方文档摘记。

目标提交是当前提交的后继时，快进通过移动当前分支指针实现，不创建合并提交。
git merge --ff-only 在可以快进时执行快进，无法快进时拒绝合并并以非零状态退出。
