package com;

import javax.persistence.*;
import java.time.LocalDateTime;

/**
 * 车轮实体类（改进版）
 * 包含审计字段和注释
 */
@Entity
@Table(name = "wheel", indexes = {
        @Index(name = "idx_id", columnList = "id"),
        @Index(name = "idx_no", columnList = "no"),
        @Index(name = "idx_time", columnList = "time")
})
public class Wheel {
    
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "no", nullable = false)
    private int no;

    @Column(name = "id", length = 50, nullable = false)
    private String id;

    @Column(name = "time", nullable = false)
    private String time;

    @Column(name = "lyhd", nullable = false)
    private double lyhd; // 轮缘厚度(mm)

    @Column(name = "lycz", nullable = false)
    private double lycz; // 轮缘厚度磨耗(mm)

    @Column(name = "tmyz", nullable = false)
    private double tmyz; // 踏面圆周磨耗(mm)

    @Column(name = "lwhd", nullable = true)
    private double lwhd; // 轮毂厚度(mm)

    @Column(name = "lj", nullable = true)
    private double lj; // 轮径(mm)

    @Column(name = "ncj", nullable = true)
    private double ncj; // 内径(mm)

    @Column(name = "created_at", nullable = true)
    private String createdAt; // 创建时间

    @Column(name = "updated_at", nullable = true)
    private String updatedAt; // 更新时间

    @Column(name = "status", length = 20, nullable = true)
    private String status; // 状态（正常/警告/危险）

    /**
     * 默认构造函数
     */
    public Wheel() {
    }

    /**
     * 带参数构造函数
     */
    public Wheel(String id, String time, double lyhd, double lycz, double tmyz, 
                 double lwhd, double lj, double ncj, int no) {
        this.no = no;
        this.id = id;
        this.time = time;
        this.lyhd = lyhd;
        this.lycz = lycz;
        this.tmyz = tmyz;
        this.lwhd = lwhd;
        this.lj = lj;
        this.ncj = ncj;
        this.status = "正常";
    }

    @Override
    public String toString() {
        return "Wheel{" +
                "no=" + no +
                ", id='" + id + '\'' +
                ", time='" + time + '\'' +
                ", lyhd=" + lyhd +
                ", lycz=" + lycz +
                ", tmyz=" + tmyz +
                ", lwhd=" + lwhd +
                ", lj=" + lj +
                ", ncj=" + ncj +
                ", status='" + status + '\'' +
                '}';
    }

    // ==================== Getters & Setters ====================

    public int getNo() {
        return no;
    }

    public void setNo(int no) {
        this.no = no;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getTime() {
        return time;
    }

    public void setTime(String time) {
        this.time = time;
    }

    public double getLyhd() {
        return lyhd;
    }

    public void setLyhd(double lyhd) {
        this.lyhd = lyhd;
    }

    public double getLycz() {
        return lycz;
    }

    public void setLycz(double lycz) {
        this.lycz = lycz;
    }

    public double getTmyz() {
        return tmyz;
    }

    public void setTmyz(double tmyz) {
        this.tmyz = tmyz;
    }

    public double getLwhd() {
        return lwhd;
    }

    public void setLwhd(double lwhd) {
        this.lwhd = lwhd;
    }

    public double getLj() {
        return lj;
    }

    public void setLj(double lj) {
        this.lj = lj;
    }

    public double getNcj() {
        return ncj;
    }

    public void setNcj(double ncj) {
        this.ncj = ncj;
    }

    public String getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(String createdAt) {
        this.createdAt = createdAt;
    }

    public String getUpdatedAt() {
        return updatedAt;
    }

    public void setUpdatedAt(String updatedAt) {
        this.updatedAt = updatedAt;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
