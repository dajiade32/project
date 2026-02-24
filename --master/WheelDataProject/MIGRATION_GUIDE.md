# 快速迁移指南

## ⚡ 5分钟快速升级

### 方式一：完全替换（推荐新项目）

```powershell
# 1. 备份原文件
Copy-Item -Path "src\main\java\com\*.java" -Destination "src\main\java\com\backup"
Copy-Item -Path "src\main\resources\application.properties" -Destination "application.properties.bak"

# 2. 替换Java文件
Copy-Item -Path "UserService_v2.java" -Destination "src\main\java\com\UserService.java" -Force
Copy-Item -Path "UserController_v2.java" -Destination "src\main\java\com\UserController.java" -Force
Copy-Item -Path "Wheel_v2.java" -Destination "src\main\java\com\Wheel.java" -Force
Copy-Item -Path "UserRepository_v2.java" -Destination "src\main\java\com\UserRepository.java" -Force

# 3. 替换配置
Copy-Item -Path "application_v2.properties" -Destination "src\main\resources\application.properties" -Force

# 4. 替换pom.xml
Copy-Item -Path "pom_v2.xml" -Destination "pom.xml" -Force

# 5. 替换HTML
Copy-Item -Path "login_v2.html" -Destination "src\main\resources\templates\login.html" -Force
Copy-Item -Path "wheels_v2.html" -Destination "src\main\resources\templates\wheels.html" -Force
```

### 方式二：增量升级（保留原文件）

**保留原文件，新增改进文件，选择性使用：**

1. **保持原有文件不变**，添加新的包结构：
   ```
   com/
   ├── common/
   │   ├── ApiResponse.java      (新)
   │   ├── GlobalExceptionHandler.java (新)
   │   └── Result.java           (新)
   ├── util/
   │   ├── DateTimeUtil.java     (新)
   │   ├── FileUtil.java         (新)
   │   └── ProcessExecutor.java  (新)
   ├── UserService.java          (原)
   └── UserController.java       (原)
   ```

2. **逐步迁移**一次迁移一个文件

---

## 🔧 数据库迁移SQL

```sql
-- 如果使用旧数据库，运行以下SQL添加新字段

ALTER TABLE wheel ADD COLUMN created_at VARCHAR(50) COMMENT '创建时间';
ALTER TABLE wheel ADD COLUMN updated_at VARCHAR(50) COMMENT '更新时间';
ALTER TABLE wheel ADD COLUMN status VARCHAR(20) DEFAULT '正常' COMMENT '状态';

-- 创建索引以提高查询性能
CREATE INDEX idx_id ON wheel(id);
CREATE INDEX idx_no ON wheel(no);
CREATE INDEX idx_time ON wheel(time);
CREATE INDEX idx_status ON wheel(status);

-- 查看索引是否创建成功
SHOW INDEX FROM wheel;
```

---

## 📋 检查清单

迁移前请检查：

- [ ] 备份原文件
- [ ] 检查Java版本 (建议1.8+)
- [ ] MySQL驱动版本 (建议8.0+)
- [ ] Spring Boot版本 (建议2.7+)
- [ ] 数据库连接字符串是否正确
- [ ] MATLAB脚本路径是否存在
- [ ] Python脚本路径是否存在

迁移后请验证：

- [ ] 项目编译成功 (`mvn clean compile`)
- [ ] 测试连接 (`mvn test`)
- [ ] 应用启动 (`mvn spring-boot:run`)
- [ ] 登录功能正常
- [ ] 数据查询正常
- [ ] 添加/编辑/删除功能正常
- [ ] 3D可视化页面可加载
- [ ] 日志记录正常 (`logs/application.log`)

---

## 🐛 常见问题

### Q1: 编译错误 "cannot find symbol"

**原因：** 新的工具类路径不对或没有import

**解决：**
```java
// 添加必要的import
import com.common.ApiResponse;
import com.util.DateTimeUtil;
import com.util.FileUtil;
import com.util.ProcessExecutor;
```

### Q2: 数据库连接失败

**原因：** application.properties中的数据库配置错误

**检查：**
```properties
# 确保这些配置正确
spring.datasource.url=jdbc:mysql://localhost:3306/test
spring.datasource.username=root
spring.datasource.password=123456
```

### Q3: Thymeleaf模板报错

**原因：** 旧的HTML文件中Thymeleaf表达式语法可能不同

**解决：** 使用提供的 `login_v2.html` 和 `wheels_v2.html`

### Q4: 日志文件路径问题

**解决：**
```properties
# 创建logs目录
logging.file.name=logs/application.log

# 或指定绝对路径
logging.file.name=D:/WheelDataProject/logs/application.log
```

### Q5: MATLAB/Python脚本找不到

**检查：**
```java
// 确保路径存在
FileUtil.fileExists("G:/WheelDataProject/code/Matlab/Main1_for_pre.m");

// 或配置环境变量后使用相对路径
String matlabPath = System.getenv("MATLAB_PATH") + "/script.m";
```

---

## 🚀 性能优化建议

### 1. 启用日志异步处理

在 `application.properties` 中添加：
```properties
logging.async.queue-size=512
logging.async.thread-name-prefix=logback
```

### 2. 数据库连接池优化

```properties
spring.datasource.hikari.maximum-pool-size=20
spring.datasource.hikari.minimum-idle=5
spring.datasource.hikari.connection-timeout=30000
spring.datasource.hikari.idle-timeout=600000
spring.datasource.hikari.max-lifetime=1800000
```

### 3. JPA批处理优化

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=20
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
```

### 4. 关闭Thymeleaf缓存（开发时）

```properties
spring.thymeleaf.cache=false
```

### 5. 启用gzip压缩

```properties
server.compression.enabled=true
server.compression.min-response-size=1024
```

---

## 📚 相关文档

- [Spring Boot 官方文档](https://spring.io/projects/spring-boot)
- [Thymeleaf 文档](https://www.thymeleaf.org/)
- [Bootstrap 5 文档](https://getbootstrap.com/docs/5.0/)
- [MySQL 文档](https://dev.mysql.com/doc/)

---

## 📞 获取帮助

1. 查看项目日志：`logs/application.log`
2. 检查Spring Boot启动日志
3. 使用浏览器开发者工具检查前端错误
4. 查看MySQL错误日志

---

**祝你升级顺利！** 🎉
