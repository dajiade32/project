package com;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
public class DatabaseConnectionTest {

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Test
    public void testConnection() {
        // 这里尝试执行一个简单的SQL查询以测试连接
        assertDoesNotThrow(() -> jdbcTemplate.queryForObject("SELECT 1", Integer.class),
                "Database connection test failed");
    }
}

