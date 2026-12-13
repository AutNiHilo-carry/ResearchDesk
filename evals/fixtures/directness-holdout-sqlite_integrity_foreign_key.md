# sqlite_integrity_foreign_key

来源：https://sqlite.org/pragma.html#pragma_foreign_key_check

项目编写的官方文档摘记。

PRAGMA integrity_check 检查数据库的低层结构一致性，不检查外键违规；检查外键应使用 PRAGMA foreign_key_check。
foreign_key_check 为每项外键违规返回一行。首列是含 REFERENCES 的子表名，第四列是违规外键的索引，与该表 PRAGMA foreign_key_list 返回的首列外键 ID 对应。
