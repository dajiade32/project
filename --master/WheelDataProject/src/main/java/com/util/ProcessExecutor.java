package com.util;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.util.concurrent.TimeUnit;

/**
 * 外部进程执行工具类
 */
public class ProcessExecutor {
    private static final Logger logger = LoggerFactory.getLogger(ProcessExecutor.class);
    private static final long TIMEOUT_SECONDS = 300; // 5分钟超时

    /**
     * 执行MATLAB脚本
     */
    public static String executeMatlabScript(String scriptPath) throws Exception {
        String[] cmd = {"matlab", "-batch", "run('" + scriptPath + "')"};
        return executeCommand(cmd, TIMEOUT_SECONDS);
    }

    /**
     * 执行Python脚本
     */
    public static String executePythonScript(String scriptPath) throws Exception {
        String[] cmd = {"python", scriptPath};
        return executeCommand(cmd, TIMEOUT_SECONDS);
    }

    /**
     * 执行通用命令
     */
    public static String executeCommand(String[] cmd, long timeoutSeconds) throws Exception {
        try {
            ProcessBuilder processBuilder = new ProcessBuilder(cmd);
            processBuilder.redirectErrorStream(true);

            Process process = processBuilder.start();

            // 读取进程输出
            StringBuilder output = new StringBuilder();
            try (BufferedReader reader = new BufferedReader(
                    new InputStreamReader(process.getInputStream()))) {
                String line;
                while ((line = reader.readLine()) != null) {
                    output.append(line).append("\n");
                }
            }

            // 等待进程完成（带超时）
            boolean completed = process.waitFor(timeoutSeconds, TimeUnit.SECONDS);
            if (!completed) {
                process.destroyForcibly();
                throw new RuntimeException("进程执行超时 (" + timeoutSeconds + "秒)");
            }

            int exitCode = process.exitValue();
            if (exitCode != 0) {
                logger.warn("进程以非零退出码结束: {}", exitCode);
                throw new RuntimeException("进程执行失败，退出码: " + exitCode);
            }

            return output.toString();
        } catch (Exception e) {
            logger.error("执行命令失败: ", e);
            throw e;
        }
    }
}
