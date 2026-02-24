package com.util;

import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;

/**
 * 日期时间工具类
 */
public class DateTimeUtil {
    private static final DateTimeFormatter INPUT_FORMATTER = 
        DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm");
    private static final DateTimeFormatter OUTPUT_FORMATTER = 
        DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss");

    /**
     * 转换时间格式：datetime-local -> yyyy-MM-dd HH:mm:ss
     */
    public static String convertTimeFormat(String timeStr) {
        try {
            LocalDateTime dateTime = LocalDateTime.parse(timeStr, INPUT_FORMATTER);
            return dateTime.format(OUTPUT_FORMATTER);
        } catch (Exception e) {
            try {
                LocalDateTime.parse(timeStr, OUTPUT_FORMATTER);
                return timeStr;
            } catch (Exception ex) {
                return timeStr;
            }
        }
    }

    /**
     * 自定义格式转换
     */
    public static String convertTimeFormat(String timeStr, String inputPattern, String outputPattern) {
        try {
            DateTimeFormatter inputFormatter = DateTimeFormatter.ofPattern(inputPattern);
            DateTimeFormatter outputFormatter = DateTimeFormatter.ofPattern(outputPattern);
            LocalDateTime dateTime = LocalDateTime.parse(timeStr, inputFormatter);
            return dateTime.format(outputFormatter);
        } catch (Exception e) {
            return timeStr;
        }
    }

    /**
     * 获取当前时间（yyyy-MM-dd HH:mm:ss格式）
     */
    public static String getCurrentDateTime() {
        return LocalDateTime.now().format(OUTPUT_FORMATTER);
    }

    /**
     * 获取当前时间（自定义格式）
     */
    public static String getCurrentDateTime(String pattern) {
        return LocalDateTime.now().format(DateTimeFormatter.ofPattern(pattern));
    }
}
