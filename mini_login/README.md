# mini_login —— 最简、可被其他 Web 调用的登录服务

独立的登录服务，其它网页/接口通过 JSON 调用，登录成功后回传**该用户的名字**。
自包含：使用自己的用户名单，不对接任何外部系统，不依赖 Moisten。

## 启动
```bash
pip install flask
python3 app.py        # http://127.0.0.1:5050
```

## 接口
| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/login` | `{username, password}` → `{ok, name, token}` |
| GET  | `/api/me?token=…` | 凭 token 取当前用户名字 |
| POST | `/api/register` | `{username, password, name}` 注册（name 为姓名） |

## 给其他 Web 调用（fetch 示例）
```js
const res = await fetch("/api/login", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ username, password })
});
const data = await res.json();
console.log(data.name);   // 登录用户的姓名
```

## 演示账号
- `caoshuheng / test123` → 曹书恒
- `zhangsan   / test123` → 张三

> 会话 token 存进程内存，重启后失效；用户数据存 `users.json`。
