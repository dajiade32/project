# Copilot 使用指引（针对 WheelDataProject）

下面的说明针对仓库中可被 AI 代理直接利用的、可验证和可执行的信息点，帮助快速进入开发节奏。

## 核心架构（大致）
- 应用类型：Spring Boot web 应用，主类：`com.DemoApplication`。
- 视图层：Thymeleaf 模板放在 `src/main/resources/templates/`（例如 `wheels.html`、`result.html`）。
- 静态资源：`src/main/resources/static/three.js-master` 包含三维可视化资源（在前端 3D 页面使用）。
- 持久层：JPA + MySQL，实体 `com.Wheel`，仓库接口 `com.UserRepository`。
- 服务/控制器：`com.UserService` 封装业务逻辑；`com.UserController` 负责页面路由、CRUD 和外部模型推理流程。

## 关键运行与调试点
- 构建与运行（maven）：

```bash
mvn clean package
mvn spring-boot:run
```

- 运行端口：由 `src/main/resources/application.properties` 配置，当前为 `server.port=8081`。
- 数据库：`application.properties` 使用 MySQL（`spring.datasource.url` 指向 `jdbc:mysql://localhost:3306/test`）。启动前确保本地 MySQL 有对应库和凭据。
- 单元测试：使用 `mvn test` 运行；仓库中存在 `DatabaseConnectionTest`（位于 `src/test/java`）。

## 项目约定与注意事项（重要、与常规不同之处）
- 登录校验是硬编码在 `com.UserService.validateUser`（账号 `admin` / 密码 `123`），不是数据库驱动的认证——调试登录时无需 DB 查询。
- 大量外部推理依赖使用绝对路径与外部进程调用：
  - Matlab 脚本通过 `ProcessBuilder` 直接调用 `matlab -batch run('G:/WheelDataProject/code/Matlab/Main1_for_pre.m')`（见 `com.UserController`）。
  - Python 推理脚本通过 `ProcessBuilder` 调用 `python G:/WheelDataProject/code/Python/inference.py`，并从磁盘读取结果文件（例如 `prediction_results.txt`、`inference_results.txt`）。
 这些路径为开发机特定路径；在其它环境中需更新为可访问的位置或改为通过配置注入。

- 数据实体主键：实体 `Wheel` 的主键字段是 `no`（自增 int），但实体另有 `id` 字符串字段作为业务 ID。Repository 使用 `findWheelById(String id)` 查询业务 id。

## 常见任务的具体提示
- 若需编辑时间格式处理逻辑，查看 `com.UserController.convertTimeFormat(...)`（datetime-local 与 `yyyy-MM-dd HH:mm:ss` 之间的转换）。
- 若需调试页面数据传递，关注 `UserController.home`：它将 `wheelPage`（分页）和 `wheelsJson` 注入模板供前端使用。
- 若要改变分页默认值，请修改 `UserController.home` 的 `page` 和 `size` 参数默认值或前端请求参数。

## 集成点与风险（给自动化 agent 的规则）
- 不要直接尝试在 CI 中运行 Matlab/Python 外部命令，除非运行环境已安装且路径正确。优先模拟或 mock 这些外部调用。
- 不要将硬编码凭据或绝对路径更改为公开值；若需要参数化，请把路径/凭据放入 `application.properties` 或环境变量并使用 `@Value` 注入。

## 快速文件参考（可跳转到示例实现）
- 应用入口：[src/main/java/com/DemoApplication.java](src/main/java/com/DemoApplication.java)
- 主控制器与视图流：[src/main/java/com/UserController.java](src/main/java/com/UserController.java)
- 业务逻辑：[src/main/java/com/UserService.java](src/main/java/com/UserService.java)
- 实体与仓库：[src/main/java/com/Wheel.java](src/main/java/com/Wheel.java), [src/main/java/com/UserRepository.java](src/main/java/com/UserRepository.java)
- 配置：[src/main/resources/application.properties](src/main/resources/application.properties)
- 前端资源：`src/main/resources/templates/` 与 `src/main/resources/static/three.js-master/`

---
请审阅以上条目并指出需要补充或修正的部分（例如你的运行环境中 Matlab/Python 路径已不同，或需要将凭据参数化）。
