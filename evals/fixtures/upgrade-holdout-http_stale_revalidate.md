# http_stale_revalidate

来源：https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2.2

项目编写的官方文档摘记。

RFC 9111 的 must-revalidate 约束过期响应：缓存须先完成到源站的成功验证，才能再次使用该过期响应。与源站断开时须返回错误，通常是 504，除非有更合适的错误状态码。
