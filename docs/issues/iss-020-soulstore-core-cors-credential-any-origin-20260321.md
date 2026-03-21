# ISS-020：CORS 允许所有来源并携带凭据，存在广泛请求伪造与暴露风险

> 状态：未修复  
> 发现日期：2026-03-21  
> 模块：`soulstore-core/app/main.py`

---

## 发现路径

- `soulstore-core/app/main.py:57-63`

## 原因分析

当前配置为：
- `allow_origins=["*"]`
- `allow_credentials=True`
  
在跨域请求中若返回凭据（Cookie/Authorization）且来源无限制，容易形成不必要的跨站请求信任面。尤其在前后端混部或多站点共享场景下，任何站点均可能尝试携带凭据访问 API。

## 解决方案

- 将 `allow_origins` 固定为受控域名列表（生产环境按环境变量管理）。
- 对管理/敏感接口增加二级来源校验（自定义 Origin/Referer 白名单）。
- 使用显式 `allow_credentials=True` 的前提下启用 CSRF 防护与 `SameSite` 策略，分离公开 API 与鉴权 API 域名边界。

