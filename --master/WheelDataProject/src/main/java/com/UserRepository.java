package com;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;
import java.util.List;

/**
 * 车轮数据仓储层（改进版）
 */
@Repository
public interface UserRepository extends JpaRepository<Wheel, Integer> {

    /**
     * 根据ID查询车轮
     */
    @Query("SELECT w FROM Wheel w WHERE w.id = :id")
    Wheel findWheelById(@Param("id") String id);

    /**
     * 获取第一条记录（按时间升序）
     */
    Wheel findFirstByOrderByIdAsc();

    /**
     * 获取最后一条记录（按时间降序）
     */
    Wheel findFirstByOrderByIdDesc();

    /**
     * 根据状态查询
     */
    @Query("SELECT w FROM Wheel w WHERE w.status = :status")
    List<Wheel> findByStatus(@Param("status") String status);

    /**
     * 查询时间范围内的记录
     */
    @Query("SELECT w FROM Wheel w WHERE w.time BETWEEN :startTime AND :endTime ORDER BY w.time DESC")
    List<Wheel> findByTimeRange(@Param("startTime") String startTime, @Param("endTime") String endTime);

    /**
     * 统计指定状态的记录数
     */
    long countByStatus(String status);
}
